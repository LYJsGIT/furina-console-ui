"""Opt-in, process-local QQ presence. Never opens a microphone, screen or chat log."""
from __future__ import annotations
from datetime import datetime,timedelta,timezone
import asyncio
import ctypes as ct
from pathlib import Path
import sqlite3
from contextlib import closing
import time
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QSpinBox,QWidget,QVBoxLayout
from panels import Tick,row,message,button
from qq_candidate._onebot import OneBot,NO_LISTENER,UNAVAILABLE,text_segment,voice_segment
from qq_candidate._config import load,QQError
from voice_out import synthesize

CN=timezone(timedelta(hours=8))
RETRYABLE=(NO_LISTENER,UNAVAILABLE,'QQ 消息通道已断开。请重新开启接收。','QQ 接收异常，已停止。请重新检查连接。',
           'QQ 消息通道未接通，请检查小号本机 WebSocket 服务。')
PHRASES={
    'hello':'忙完了吗？记得喝点水，休息一会儿。我在这里等你回来。',
    'game_check':'游戏脚本已暂停，有一步需要在电脑上核对。未自动重试，请回到控制台查看。',
    'game_done':'本次选择的游戏步骤已有回执，请在控制台的执行记录中核对。'}
LABELS={'sr':'崩铁','zzz':'绝区零','gi_a':'原神大号','gi_b':'原神小号'}
DELAYS=(3,12,45)


def idle_seconds():
    """Read elapsed time only. No keys, mouse events, window titles or screenshots."""
    class Last(ct.Structure):
        _fields_=[('size',ct.c_uint32),('tick',ct.c_uint32)]
    try:
        v=Last(ct.sizeof(Last),0)
        if not ct.windll.user32.GetLastInputInfo(ct.byref(v)):return None
        delta=(ct.windll.kernel32.GetTickCount()-v.tick)&0xffffffff
        return delta//1000 if delta < (1<<31) else None
    except Exception:return None


def quiet(now):
    return now.hour>=23 or now.hour<8


def claim_once(directory,day,kind,slot):
    """A pending send consumes this day's allowance, even after an ambiguous reply."""
    with closing(sqlite3.connect(Path(directory)/'away_receipts.sqlite3',timeout=.25)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('CREATE TABLE IF NOT EXISTS daily(day TEXT,kind TEXT,slot TEXT,PRIMARY KEY(day,kind,slot))')
        with db:
            db.execute("DELETE FROM daily WHERE day<?",((day-timedelta(days=8)).isoformat(),))
            return db.execute("INSERT OR IGNORE INTO daily VALUES(?,?,?)",(day.isoformat(),kind,slot)).rowcount==1


class Away:
    def __init__(self,owner,listen):
        self.o=owner
        self.timer=QTimer(owner)
        self.timer.setInterval(15000)
        self.timer.timeout.connect(self.tick)
        self.card=QWidget()
        box=QVBoxLayout(self.card)
        box.setContentsMargins(0,2,0,0)
        self.card.box=box
        self.retry=Tick('短时断线自动重连')
        self.hello=Tick('离席问候')
        self.games=Tick('游戏回执')
        self.voice=Tick('问候使用本机芙宁娜音色')
        self.minutes=QSpinBox()
        self.minutes.setRange(1,120)
        self.minutes.setValue(10)
        self.minutes.setSuffix(' 分钟')
        self.minutes.setAccessibleName('键鼠无操作时间')
        self.expand=button('离席与重连',self.toggle,'ghost')
        self.state=message('未开启离席通知。')
        row(self.card,self.retry,self.hello,self.games,None)
        row(self.card,'键鼠空闲',self.minutes,self.voice,None)
        box.addWidget(message('本次接收期间生效，只发给你的个人 QQ。离席后每天最多问候一次，游戏回执仅发文字。离席才会提醒，语音合成失败时改发文字。北京时间 23 点至次日 8 点不主动发送。断线最多重试 3 次，不补发旧消息。'))
        box.addWidget(self.state)
        listen.box.addWidget(self.card)
        self.card.hide()
        self.binding=self.snapshot=self.epoch=self.options=None
        self.attempts=0
        self.sending=self.recovering=None
        self.claimed=set()
        self.hello.toggled.connect(self.refresh)
        self.games.toggled.connect(self.refresh)
        self.retry.toggled.connect(self.refresh)
        self.voice.toggled.connect(self.refresh)
        self.minutes.valueChanged.connect(self.refresh)
        self.refresh()

    def toggle(self):
        self.card.setVisible(self.card.isHidden())
        self.expand.setText('收起离席设置')
        self.refresh()

    def controls(self):
        return (self.retry.isChecked(),self.hello.isChecked(),self.games.isChecked(),
                self.voice.isChecked() and self.hello.isChecked(),self.minutes.value())

    def refresh(self,*_):
        o=self.o
        editable=not (o._qq_active or o._qq_failed or o._qq_job or o._qq_drain or self.recovering)
        retry,hello,games,voice,minutes=self.controls()
        for w in (self.retry,self.hello,self.games):w.setEnabled(editable)
        self.minutes.setEnabled(editable and (hello or games))
        self.voice.setEnabled(editable and hello and o.store.data.get('speech_source','cosy3')=='cosy3')
        if editable:
            selected=[name for use,name in ((retry,'重连'),(hello,'语音问候' if voice else '文字问候'),(games,'游戏回执')) if use]
            self.state.setText('点「开启接收」后启用'+'、'.join(selected)+'。' if selected else '按需勾选，普通私聊不受安静时段影响。')
        if self.card.isHidden():
            self.expand.setText('离席与重连 · 已选' if any((retry,hello,games)) else '离席与重连')

    def arm(self,epoch,snapshot):
        self.binding=getattr(self.o._qq_bridge,'_pair',None)
        self.snapshot=snapshot
        self.epoch=epoch
        self.options=self.controls()
        self.attempts=0
        self.claimed.clear()
        self.state.setText('短时断线会复核绑定，最多重连 3 次。' if self.options[0] else '本次未启用离席与重连。')
        if self.options[1] or self.options[2]:
            self.state.setText('离席提醒待命。回到桌面后不会补发。')
            self.timer.start()

    def stop(self, *, keep_choices=False):
        self.timer.stop()
        self.binding=self.snapshot=self.epoch=self.options=None
        pending=[]
        for job in (self.sending,self.recovering):
            if job and not job.done() and job is not asyncio.current_task(loop=self.o.loop):
                job.cancel()
                pending.append(job)
        self.sending=self.recovering=None
        if not keep_choices:
            for item in (self.voice,self.hello,self.games,self.retry):item.setChecked(False)
        return pending

    def same(self):
        o=self.o
        return bool(self.binding is not None and self.epoch is not None and o._qq_live(self.epoch)
                    and o._qq_active and self.controls()==self.options and o._qq_matches(self.snapshot))

    def available(self):
        b=self.o._qq_bridge
        return (self.same() and b.running and not getattr(b,'waiting',False)
                and not self.recovering and self.binding==getattr(b,'_pair',None)
                and not self.o._qq_job and not self.o._qq_drain)

    def away(self):
        idle=idle_seconds()
        return type(idle) is int and idle>=60*self.options[4]

    def tick(self):
        if not self.available():return
        now=datetime.now(CN)
        if quiet(now):
            self.state.setText('安静时段内不主动发送，收到个人私聊仍可回复。')
            return
        if not self.away():
            self.state.setText('键鼠仍在使用，离席后再通知。')
            return
        if self.options[1]:self.notice('hello')

    def notice(self,kind,slot=''):
        if kind not in PHRASES or self.sending or not self.available():return
        if kind=='hello':
            if slot or not self.options[1]:return
        elif slot not in LABELS or not self.options[2]:return
        stamp=datetime.now(CN)
        day=(stamp if kind=='hello' else stamp-timedelta(hours=4)).date()
        key=(day,kind,slot)
        if key in self.claimed or quiet(stamp) or not self.away():return
        epoch=self.epoch
        expires=time.monotonic()+90
        wording=(LABELS[slot]+' · ' if slot else '')+PHRASES[kind]
        def valid():
            now=datetime.now(CN)
            business=(now if kind=='hello' else now-timedelta(hours=4)).date()
            return (self.epoch==epoch and day==business and self.available() and not quiet(now)
                    and time.monotonic()<expires and self.away())
        async def send():
            try:
                if not valid():return
                self.claimed.add(key)
                if not claim_once(self.o.store.folder,*key):
                    self.state.setText('今天已有发送记录，未重复提醒。')
                    return
                voice=kind=='hello' and self.options[3] and self.snapshot[2]['speech_source']=='cosy3'
                segment=text_segment(wording)
                if voice:
                    try:segment=voice_segment(await synthesize({'speech_source':'cosy3'},wording,phone=True))
                    except Exception:
                        if not valid():return
                        # One text fallback is permitted only before any send.
                if not valid():return
                async with OneBot(valid) as api:
                    if api.cfg!=self.binding or not valid():return
                    result=await api.send(segment)
                    if self.epoch==epoch:self.state.setText(result)
            except asyncio.CancelledError:raise
            except Exception:
                if self.epoch==epoch:self.state.setText('提醒结果未核实，本次不重发。请查看手机私聊。')
            finally:
                if self.sending is asyncio.current_task():self.sending=None
        self.sending=self.o.loop.create_task(send())

    def reconnect(self,info):
        o=self.o
        if (not self.same() or info not in RETRYABLE or not self.options[0] or self.recovering
            or o._qq_job or o._qq_drain or self.attempts>=len(DELAYS)):return False
        if self.sending:self.sending.cancel()
        o._qq_epoch+=1
        self.epoch=o._qq_epoch
        epoch=self.epoch
        async def recover():
            try:
                while self.same() and self.attempts<len(DELAYS):
                    wait=DELAYS[self.attempts]
                    self.attempts+=1
                    o.qq_reply_state.setText(f'连接中断，{wait} 秒后第 {self.attempts} 次复核。不会重发消息。')
                    await asyncio.sleep(wait)
                    if not self.same():break
                    try:
                        fresh=await asyncio.to_thread(load)
                        if self.binding!=fresh or not self.same():break
                        await o._qq_listen(epoch,self.snapshot,reuse=True)
                        if not self.same() or not o._qq_bridge.running or o._qq_bridge._pair!=self.binding:break
                        o.qq_reply_state.setText('已重新核对桌宠 QQ 和个人 QQ。只接收后续消息。')
                        return
                    except QQError as exc:
                        if str(exc) not in RETRYABLE:break
                    except Exception:break
                if o._qq_live(epoch):o._qq_cancel('连接未恢复或绑定已变，请检查桌宠 QQ 后手动开启。',('err','已断开'))
            finally:
                if self.recovering is asyncio.current_task():self.recovering=None
                if not o.shutdown:o._qq_refresh()
        self.recovering=o.loop.create_task(recover())
        o._qq_refresh()
        return True
