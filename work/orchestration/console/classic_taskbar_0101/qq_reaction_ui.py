"""QQ sticker options and an explicit local picture picker. Preview never sends."""
from __future__ import annotations

import asyncio
from pathlib import Path

from PySide6.QtCore import Qt, QByteArray, QBuffer, QIODevice, QSignalBlocker, QTimer, QSize
from PySide6.QtGui import QImage, QImageReader, QPixmap, QIcon
from PySide6.QtWidgets import (QLabel, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QVBoxLayout,
                               QWidget, QScrollArea, QToolButton, QSizePolicy, QButtonGroup)
from panels import Card, Tick, button, row, message, badge
from qq_candidate import _config, QQError
from qq_reactions import Choices, ITEMS, Library, checked_png, choose
from qq_social_memory import model_key


def picture_from_file(path):
    """Only an explicitly selected local static image can replace the previewed slot."""
    p=Path(path).absolute()
    if (str(p).startswith(('\\\\','//')) or p.resolve(strict=True)!=p or not p.is_file()
            or p.stat().st_size>4*1024*1024):
        raise ValueError('not a local picture')
    with p.open('rb') as f:
        raw=f.read(4*1024*1024+1)
    if len(raw)>4*1024*1024:
        raise ValueError('too large')
    data=QByteArray(raw)
    src=QBuffer(data)
    src.open(QIODevice.ReadOnly)
    reader=QImageReader(src)
    reader.setDecideFormatFromContent(True)
    fmt=bytes(reader.format()).lower()
    if fmt not in (b'png', b'jpeg', b'jpg', b'webp') or reader.imageCount()!=1:
        raise ValueError('not static')
    if fmt==b'png' and b'acTL' in raw or fmt==b'webp' and b'ANIM' in raw:
        raise ValueError('animated')
    size=reader.size()
    if (min(size.width(),size.height())<24 or max(size.width(),size.height())>4096
            or size.width()*size.height()>8_000_000):
        raise ValueError('bad size')
    reader.setAutoTransform(True)
    image=reader.read()
    if image.isNull():
        raise ValueError('decode')
    if max(image.width(),image.height())>320:
        image=image.scaled(320,320,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    # Create a fresh pixel surface; strip camera, profile, name and other file metadata.
    from PySide6.QtGui import QPainter
    clean=QImage(image.size(), QImage.Format_RGBA8888)
    clean.fill(Qt.transparent)
    paint=QPainter(clean)
    try:
        paint.drawImage(0,0,image)
    finally:
        paint.end()
    encoded=QByteArray()
    out=QBuffer(encoded)
    out.open(QIODevice.WriteOnly)
    if not clean.save(out,'PNG'):
        raise ValueError('encode')
    return checked_png(bytes(encoded))


def icon(raw):
    pix=QPixmap()
    if not pix.loadFromData(raw,'PNG') or pix.isNull():
        raise ValueError('preview')
    return QIcon(pix)


def detail():
    label=message()
    label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    label.setMinimumWidth(0)
    return label


class Gallery(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.console=owner
        self.lib=Library(owner.store)
        self.setWindowTitle('芙宁娜 · QQ 表情包')
        self.resize(548,506)
        outer=QVBoxLayout(self)
        outer.setSpacing(9)
        outer.addWidget(message('选一张查看使用场景。换图只改本机这一格，原图保留。'))
        frame=QScrollArea()
        frame.setWidgetResizable(True)
        frame.setFrameShape(QScrollArea.NoFrame)
        panel=QWidget()
        layout=QGridLayout(panel)
        layout.setContentsMargins(3,3,3,3)
        layout.setSpacing(6)
        frame.setWidget(panel)
        outer.addWidget(frame,1)
        self.group=QButtonGroup(self)
        self.slots={}
        for i,(code,meta) in enumerate(ITEMS.items()):
            b=QToolButton()
            b.setMinimumSize(90,88)
            b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
            b.setCheckable(True)
            b.setAccessibleName(meta['label'])
            b.setText(meta['label'])
            b.setIconSize(QSize(76,76))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setToolTip(meta['use'])
            b.setStyleSheet('QToolButton{border:1px solid #dae6f6;border-radius:9px;background:white;color:#18365e;padding:4px;}'
                            'QToolButton:hover{background:#f1f6ff;} QToolButton:checked{background:#e5efff;border-color:#245bdb;color:#123eaa;font-weight:bold;}')
            self.group.addButton(b,i)
            self.slots[code]=b
            layout.addWidget(b,i//4,i%4)
            self.refresh_icon(code)
        self.note=detail()
        self.note.setMinimumHeight(36)
        outer.addWidget(self.note)
        line=QHBoxLayout()
        self.edit=button('换成本机图片',self.pick)
        self.undo=button('恢复原图',self.restore,'ghost')
        line.addWidget(self.edit)
        line.addWidget(self.undo)
        line.addStretch()
        line.addWidget(button('完成',self.accept,'primary'))
        outer.addLayout(line)
        self.group.idClicked.connect(lambda i:self.select(tuple(self.slots)[i]))
        self.select(next(iter(self.slots)))

    def refresh_icon(self,code):
        try:
            self.slots[code].setIcon(icon(self.lib.picture(code)))
        except Exception:
            self.slots[code].setIcon(QIcon())

    def select(self,code):
        self.selected=code
        self.slots[code].setChecked(True)
        custom=self.lib.custom(code)
        self.undo.setEnabled(custom)
        meta=ITEMS[code]
        self.note.setText(('自选图片' if custom else '原神官方')+' · '+meta['label']+'    '+meta['use'])

    def pick(self):
        name,_=QFileDialog.getOpenFileName(self,'选择本机表情图片','','静态图片 (*.png *.jpg *.jpeg *.webp)')
        if name:self.install(name)

    def install(self,name=None):
        try:
            if self.console.shutdown or self.console._qq_closed:
                return
            raw=picture_from_file(name) if name else None
            if raw:icon(raw)
            self.lib.replace(self.selected,raw)
            self.console._cancel_reactions()
            self.refresh_icon(self.selected)
            self.select(self.selected)
            self.note.setText('已保存，下一次匹配时使用新图。' if name else '已恢复这一格的官方原图。')
        except Exception:
            self.note.setText('未更新。请选择 4 MB 内的本机静态 PNG、JPG 或 WebP，或检查文件权限。')

    def restore(self):
        self.install()


class ReactionPanel:
    def _make_reactions(self):
        self._reaction_library=None
        self._reaction_options=Choices()
        self._reaction_recipient=None
        self._reaction_test=None
        self._reaction_generation=object()
        card=self.reaction_card=Card('AI 自动配表情')
        self.reaction_badge=QLabel()
        card.header.addWidget(self.reaction_badge)
        self.reaction_gallery=button('查看和换图',self._open_gallery,'ghost')
        card.header.addWidget(self.reaction_gallery)
        self.reaction_dm=Tick('个人私聊配表情')
        self.reaction_group=Tick('群聊配表情')
        self.reaction_try=button('试选一次',self._test_reaction)
        self.reaction_try.setToolTip('向当前模型发送固定的祝贺示例，仅在本机预览，不发到 QQ。')
        row(card,self.reaction_dm,self.reaction_group,None,self.reaction_try)
        self.reaction_hint=detail()
        card.box.addWidget(self.reaction_hint)
        self.reaction_preview=QLabel()
        self.reaction_preview.hide()
        self.reaction_state=detail()
        row(card,self.reaction_preview,self.reaction_state).setStretch(1,1)
        self._load_reactions()
        self.reaction_dm.toggled.connect(self._change_reactions)
        self.reaction_group.toggled.connect(self._change_reactions)
        return card

    def _go_reactions(self):
        self.nav.setCurrentRow(9)
        def focus():
            self.stack.widget(9).sc.verticalScrollBar().setValue(max(0,self.reaction_card.y()-12))
            self.reaction_dm.setFocus()
        QTimer.singleShot(0,focus)

    def _cancel_reactions(self,scope=None):
        hub=getattr(self._qq_bridge,'reactions',None)
        if hub:hub.reset(scope)
        self._reaction_generation=object()
        if self._reaction_test is not None:
            self._reaction_test.cancel()
            self._reaction_test=None
        self.reaction_try.setEnabled(True)
        self.reaction_preview.clear()
        self.reaction_preview.hide()

    def _reaction_hint(self):
        if not hasattr(self,'reaction_hint'):return
        p=self._reaction_options
        issues=[]
        if p.personal and self.qq_mode.currentData()!='chat':
            issues.append('个人私聊请先选「对话模型」。')
        if p.group and self._social_policy.mode=='off':
            issues.append('群聊未开启，不会发到群里。')
        enabled=(p.personal and self.qq_mode.currentData()=='chat' or
                 p.group and self._social_policy.mode!='off')
        status=('已生效' if self._qq_active and self._qq_bridge.running else '已选好') if enabled else (
            '待开启回复' if p.personal or p.group else '未开启')
        if enabled and self._qq_active and getattr(self._qq_bridge, 'waiting', False):
            status='等待恢复'
        badge(self.reaction_badge,'ok' if status=='已生效' else 'saved' if enabled else 'idle',status)
        self.reaction_hint.setText(''.join(issues)+'每轮用当前模型额外判断一次，只看本轮的简短问答。适合才附一张，同一聊天 60 秒内不重复同一张。')

    def _set_reactions(self, lib, options):
        if self._reaction_library is None or lib is None or self._reaction_library.cfg!=lib.cfg or self._reaction_library.key!=lib.key:
            self._cancel_reactions()
        else:
            for key in ('personal','group'):
                if getattr(options,key)!=getattr(self._reaction_options,key):
                    self._cancel_reactions(key)
        self._reaction_library=lib
        self._reaction_options=options
        self._reaction_recipient=model_key(self.store) if options.personal or options.group else None
        self._render_reactions()

    def _render_reactions(self):
        with QSignalBlocker(self.reaction_dm),QSignalBlocker(self.reaction_group):
            self.reaction_dm.setChecked(self._reaction_options.personal)
            self.reaction_group.setChecked(self._reaction_options.group)
        self._reaction_hint()

    def _load_reactions(self):
        self._cancel_reactions()
        lib=None
        opts=Choices()
        info='内置 12 张芙宁娜表情。「试选一次」用固定的祝贺示例，只在这里预览。'
        try:
            if not ITEMS:raise ValueError
            if (Path(self.store.folder)/'qq-reactions').is_dir():
                lib=Library(self.store)
                opts=lib.read()
                if lib.stale:info='模型已变化，表情已暂停。请重新勾选要开启的范围。'
        except Exception:
            lib=None
            info='无法读取表情设置。请先点「检查连接」或核对程序文件。'
        self._set_reactions(lib,opts)
        self.reaction_state.setText(info)

    def _change_reactions(self):
        if self.shutdown or self._qq_closed:return
        wanted=Choices(self.reaction_dm.isChecked(),self.reaction_group.isChecked())
        old=self._reaction_options
        try:
            if not ITEMS:raise ValueError
            lib=Library(self.store)
            if self._qq_active and self._qq_bridge._pair!=lib.cfg:
                raise QQError('QQ 绑定已变化。请先停止接收并检查连接。')
            if self._reaction_library and lib.key!=self._reaction_library.key:
                self._load_reactions()
                return
            lib.save(wanted)
            self._set_reactions(lib,wanted)
            self.reaction_state.setText('已保存。只给符合回复条件的新消息配图，不额外开启群回复。')
        except Exception as exc:
            if old.personal and not wanted.personal or old.group and not wanted.group:
                self._cancel_reactions()
                self._reaction_options=wanted
                self.reaction_state.setText('本次已关闭，未能保存。重开前请检查设置目录。')
            else:
                self.reaction_state.setText(str(exc) if isinstance(exc,QQError) else '未能保存，已恢复原选择。请检查对话模型、账号绑定和目录权限。')
            self._render_reactions()

    def _open_gallery(self):
        try:
            dlg=Gallery(self)
            dlg.exec()
            dlg.deleteLater()
        except Exception:
            self.reaction_state.setText('图库未能打开。请核对桌宠 QQ 绑定和程序的表情文件。')

    def _test_reaction(self):
        from api_backend import call
        if self.shutdown or self._qq_closed or self._reaction_test:return
        if not self.store.chat():
            self.reaction_state.setText('请先到「模型」页保存并启用对话模型。')
            return
        generation=self._reaction_generation
        self.reaction_preview.hide()
        self.reaction_state.setText('正在试选，示例是「我终于考过驾照啦！」。不会发给 QQ。')
        self.reaction_try.setEnabled(False)
        async def test():
            try:
                code=await choose(call,self.store.chat(),'我今天终于考过驾照啦！','太厉害啦！给你颁发一枚勇气勋章！')
                if generation!=self._reaction_generation or self.shutdown:return
                if code:
                    raw=Library(self.store).picture(code)
                    self.reaction_preview.setPixmap(icon(raw).pixmap(QSize(64,64)))
                    self.reaction_preview.show()
                    self.reaction_state.setText('「我终于考过驾照啦！」选中「'+ITEMS[code]['label']+'」。仅本机预览，未发到 QQ。')
                else:
                    self.reaction_state.setText('模型本次没有选择表情。没有发送 QQ 消息。')
            except Exception:
                if generation==self._reaction_generation:
                    self.reaction_state.setText('试选未完成。请检查模型连接和本机图库。正常回复不受影响。')
            finally:
                if self._reaction_test is asyncio.current_task():
                    self.reaction_try.setEnabled(True)
                    self._reaction_test=None
        self._reaction_test=self.loop.create_task(test())
