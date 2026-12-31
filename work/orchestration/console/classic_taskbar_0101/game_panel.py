"""Four game-day profiles. Reads only the current slot's local structured receipts."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json,os,tempfile
from PySide6.QtCore import QTimer,Qt
from PySide6.QtWidgets import QWidget,QGridLayout,QLabel,QVBoxLayout,QTabWidget,QSizePolicy
from legacy_ui import SectionStack
from panels import Card,row,button,message,badge
from daily_editor import SlotForm as BaseForm
from daily_rules import validate,defaults

ROOT=Path(__file__).resolve().parents[4]/'evidence'
NAMES={'sr':'崩铁','zzz':'绝区零','gi_a':'原神大号','gi_b':'原神小号'}
STAGES={'role_verified':'已核对角色','training_target':'已核对培养目标','open_team':'已核对挑战费用',
'start_once':'挑战已提交，待结算','enable_auto':'已请求自动战斗','settlement_screen':'结算画面待核',
'exit_stage':'正在复核开拓力','item_receipt':'已收到分项回执','enter_current_login':'进入游戏',
'world_role_verified':'已核对角色','store_verified':'录像店已核实','scratch_verified':'刮卡已核实',
'coffee_verified':'咖啡已核实','patrol_budget':'已读巡防预算','patrol_clear':'巡防结算',
'finish_patrol':'巡防结束','daily_checked':'手册已核实','mail_checked':'邮件已检查',
'crafted':'已合成浓缩树脂','bonus_verified':'委托奖励已核实','expedition_verified':'派遣已核实',
'start_script':'正在挑战','loot_verified':'已核实副本掉落','natural_verified':'已核实树脂消耗',
'end_resin':'体力阶段结束','mail_rewards_verified':'邮件奖励已核实','stage2_verified':'奇遇第二关已核实',
'desktop_exit_verified':'已退出','desktop_exit_requested':'已请求退出','switched_slots_verified':'已切换账号','process_exit_verified':'进程已退出',
'closed_verified':'进程已退出','partial_exit_verified':'已退出，有待核项','watch_timeout':'等待超时'}
STAGES.update({'open_phone_entry':'已打开菜单','collect_commission':'已请求委托奖励',
 'commission_initial':'已核对委托','activity':'已请求实训奖励','event_card_requested':'检查活动页面',
 'event_checked':'已核实活动页','pass_exp_once':'已请求勋礼经验','pass_rewards_once':'已请求勋礼奖励',
 'mail_icon_verified':'已找到邮件入口','collect_free_attachments':'已请求免费附件',
 'partial_exit_request':'已请求退出','claim_requested':'领取待核','reward_popup':'已识别奖励弹窗',
 'goto_video':'前往录像店','goto_coffee':'前往咖啡店','goto_scratch':'前往报刊亭',
 'sortie_1':'已请求首场巡防','rush':'接近敌人','release':'已结束攻击','repeat':'正在续战',
 'guild_dialog':'协会对话','teleport_mond':'传送蒙德','table_ok':'已到合成台','craft_pending':'合成待核',
 'use_condensed':'掉落待核','use_natural':'树脂消耗待核','flower':'已到地脉之花','script_result':'战斗结果待核'})

for text,actions in (
    ('前往炼金台','regions mond city_anchor anchor_list teleport_mond grass_walk toward_bench'),
    ('核对合成','table_ok bench_open craft_pending received_condensed'),
    ('领取委托','guide commission claim_points commission_reward_seen'),
    ('委托已核实','commission_verified'),
    ('前往协会','guild_route_begin head_street clear_post guild_flag_ok to_steps past_planter downstairs guild_flowers_ok at_counter guild_step'),
    ('偏航，重走路线','guild_retry'),('路线停止，待核','guild_route_stop'),
    ('协会奖励与派遣','guild_dialog guild_dialog_seen bonus bonus_verified guild_again expedition exp_rewards renew_same'),
    ('核对幽境','stygian stage_before locate_stygian teleport_stygian stage_waypoint arena_entry solo prepare_battle select_2'),
    ('战斗中','alt_combat e2_attempt e2_verified rotation_23241 rotation_3241 skirk_eq again alt_again'),
    ('核对地脉之花','script_result flower_step flower use_condensed use_natural'),
    ('领取纪行','battle_pass bp_tasks bp_all bp_jobs_verified bp_levels bp_free'),
    ('活动检查','events event_marker event_overview event_overviews_checked review_stages'),
    ('尘歌壶','pot_list pot peak pot_waypoint tp_tubby repeat_bird repeat_view collect_currency jar_verified friendship'),
    ('千星奇域','lobby_menu solo_fav_0 solo_fav_1 weekly_open chronicle_claim'),
    ('录像店','goto_video interact_18 clerk_target_highlighted store_income_closed start_store auto_shelf confirm_store'),
    ('刮卡','goto_scratch scratch_panel scratch'),('免费咖啡','goto_coffee enter_coffee coffee_intent free_coffee_80 coffee_closed'),
    ('城募奖励','growth growth_checked levels levels_checked'),('签到','celebration checkin_verified gift ticket_verified')):
    STAGES.update(dict.fromkeys(actions.split(),text))

def game_day():
    return (datetime.now(timezone(timedelta(hours=8)))-timedelta(hours=4)).strftime('%Y%m%d')

def ledger(slot,day,root=ROOT):
    gi=slot.startswith('gi_')
    base=(root/'G2-02'/('gi_'+day)/('main' if slot=='gi_a' else 'alt') if gi else
          root/'G2-03'/(('hsr_' if slot=='sr' else 'zzz_')+day))
    path=base/'run.jsonl'
    return path

def load_receipts(slot,day,root=ROOT):
    path=ledger(slot,day,root)
    base=path.parent
    gi=slot.startswith('gi_')
    if path.stat().st_size>4_000_000: raise ValueError
    rows=[json.loads(x) for x in path.read_text('utf-8-sig').splitlines() if x.strip()]
    if not rows or any(type(r)!=dict or str(r.get('day','')).replace('-','')!=day or
            (gi and r.get('slot')!=base.name) for r in rows):raise ValueError
    field='action' if slot=='sr' else 'event'
    for r in rows:
        stamp=r.get('at',r.get('time'))
        if type(r.get(field))!=str or type(stamp)!=str or len(stamp)!=8:
            raise ValueError
        if any(type(r[n])!=int or not 0<=r[n]<=100000 for n in
               ('remaining','cost','waves','spent','number','battery','stage') if n in r and
               ((r[field]=='wave' and n=='number') or (r[field]=='start_once' and n=='waves') or
                (r[field]=='item_receipt' and n in ('spent','remaining') and r.get('item')=='battle') or
                (r[field]=='patrol_clear' and n=='battery') or
                (r[field]=='natural_verified' and n=='cost') or
                (r[field]=='final_resin' and n=='remaining') or
                (r[field] in ('repeat','rush','sortie_1','release') and n=='stage'))):
            raise ValueError
    return rows

def progress(slot,day,root=ROOT,*,records=None):
    gi=slot.startswith('gi_')
    try:
        rows=load_receipts(slot,day,root) if records is None else records
        last=rows[-1]
        stamp=last.get('at',last.get('time',''))
        datetime.strptime(stamp,'%H:%M:%S')
        key='action' if slot=='sr' else 'event'
        evt=last[key]
        if type(evt)!=str:raise ValueError
        note=STAGES.get(evt,'有新记录')
        if evt=='adjust_camera':note='正在调整朝向'
        if evt=='final_resin':note='树脂结余 %d'%last['remaining']
        if evt=='guild_retry':note='偏航，重走路线'
        if evt=='bp_levels_no_visible_claim':note='未见可领纪行奖励'
        if evt=='item_receipt':
            item={'daily':'每日实训','commission':'委托','pass_exp':'勋礼经验','pass_rewards':'勋礼奖励',
                  'mail':'邮件','event':'签到','event_cards':'活动概览'}.get(last.get('item'),'分项')
            note=item+{'confirmed':'已核实','none':'暂无可领'}.get(last.get('status'),'待核实')
        if evt=='wave':
            waves=next(x['waves'] for x in reversed(rows) if x[key]=='start_once')
            note='战斗第 %d / %d 波'%(last['number'],waves)
        if evt=='item_receipt' and last.get('item')=='battle' and last.get('status')=='confirmed':
            note='开拓力已用 %d，余 %d'%(last['spent'],last['remaining'])
        if evt=='supervised_partial_end':note='主线结束，仍有待核项'
        if evt=='patrol_clear':note='巡防已完成 %d 场'%sum(x[key]==evt for x in rows)
        if evt=='loot_verified':note='已核实 %d 次掉落'%sum(x[key]==evt for x in rows)
        if evt in ('repeat','rush','sortie_1','release'):note='巡防第 %d 场，待结算'%last['stage']
        if evt=='events_checked':note='活动已检查'
        if evt=='desktop_exit_requested':note='已申请退出'
        if evt=='partial_exit_verified' and last.get('mail')=='unconfirmed':note='已退出，邮件待核'
        if evt=='process_exit_verified':note='已退出'
        if evt=='switched_slots_verified':note='已切号'
        if evt in ('partial_exit_verified','process_exit_verified','switched_slots_verified','desktop_exit_verified','desktop_exit_requested','patrol_exhausted','finish_patrol'):
            if gi:
                spent=sum(60 if x[key]=='loot_verified' else x['cost'] for x in rows if x[key] in ('loot_verified','natural_verified'))
                balances=[x['remaining'] for x in rows if x[key]=='final_resin']
                if balances:note+=' · 余 %d'%balances[-1]
                elif spent:note+=' · 用 %d'%spent
            else:
                receipts=[x for x in rows if x[key]=='patrol_clear' or (x[key]=='item_receipt' and x.get('item')=='battle' and x.get('status')=='confirmed')]
                if receipts:
                    rem=receipts[-1]['remaining' if slot=='sr' else 'battery']
                    note+=' · 余 %d'%rem
        kind='ok' if evt in ('closed_verified','process_exit_verified','switched_slots_verified','desktop_exit_verified') else 'saved'
        if '待核' in note or '超时' in note:kind='err'
        return kind,note,stamp
    except FileNotFoundError:return 'idle','暂无记录','—'
    except (ValueError,OSError,KeyError,TypeError,OverflowError,StopIteration,RecursionError):return 'err','记录待复核','—'

from PySide6.QtWidgets import (QFrame, QHBoxLayout, QSpinBox, QTimeEdit,
                               QPushButton, QButtonGroup, QMessageBox)
from panels import Tick, ArrowCombo
from game_plan import load_plan, scopes

# Slot order in the file is a contract. Display order can be changed independently.
GOALS = {
    'gi_auto': '按活动选本 · 爆发期幽境，其余圣遗物',
    'gi_artifact': '最新圣遗物秘境',
    'gi_onslaught': '幽境危战',
    'sr_training': '培养清单 · 突破 → 素材 → 遗器',
    'zzz_disc': '最新驱动盘 · 含免费咖啡 +80',
    'none': '不消耗体力',
}
TASKS = {
    'sr': ('委托与每日实训', '无名勋礼与邮件'),
    'zzz': ('录像店、刮卡与活跃度', '丽都城募与邮件'),
    'gi_a': ('每日委托与探索派遣', '纪行与邮件'),
    'gi_b': ('每日委托与探索派遣', '纪行与邮件'),
}
GOAL_HELP = {
    'gi_artifact': '圣遗物秘境仅能保存目标，尚未接入跨日脚本。',
    'gi_auto': '先核实「紊乱爆发期」。圣遗物分支待接入，判断不清时暂停。',
    'gi_onslaught': '只用浓缩和自然树脂，奖励进度满后仍以实际掉落为准。',
    'sr_training': '计划用自然开拓力培养角色，不用后备。跨日开战仍需确认波数。',
    'zzz_disc': '仅领取免费 +80 咖啡。确认驱动盘套装和单次消耗后再开战。',
    'none': '跳过刷本、合成树脂与咖啡。请至少勾选一项其他任务。',
}

def task_names(key):
    a, b = TASKS[key]
    out = dict(routine=a, pass_mail=b, events='活动免费奖励')
    if key.startswith('gi_'):
        out['home'] = '尘歌壶 · 周一、三、六'
    if key == 'gi_a':
        out['encounters'] = '千星奇域 · 两关及奖励'
    return out


class Form(BaseForm):
    """Keep the checked serializer and installer shared with daily_editor.SlotForm."""
    def __init__(self, seed, changed):
        QWidget.__init__(self)
        self.slot = key = seed['slot']
        self.included = Tick('加入计划')
        self.included.setAccessibleName(NAMES[key]+'加入计划')
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 5, 0, 0)
        box.setSpacing(6)
        top = QHBoxLayout()
        top.addWidget(self.included)
        self.summary = message()
        self.presets = ArrowCombo()
        self.presets.setAccessibleName(NAMES[key]+'快捷设置')
        for caption,mode in (('快捷设置',''),('日常全选','all'),('仅通行证、邮件和活动','rewards'),('只用体力','spend'),('还原此号','restore')):
            self.presets.addItem(caption,mode)
        self.presets.setMinimumContentsLength(9)
        self.presets.setToolTip('只修改当前账号的目标和任务，保留加入状态与时间偏好')
        top.addWidget(self.summary, 1)
        self.more = button('时间偏好', self.toggle_timing, 'ghost')
        top.addWidget(self.presets)
        top.addWidget(self.more)
        box.addLayout(top)
        self.options = QWidget()
        grid = QGridLayout(self.options)
        grid.setContentsMargins(0,0,0,0)
        grid.setVerticalSpacing(6)
        grid.setHorizontalSpacing(12)
        self.goal = ArrowCombo()
        self.goal.setAccessibleName(NAMES[key]+'体力目标')
        self.goal.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        for choice in (('gi_auto','gi_artifact','gi_onslaught') if key.startswith('gi_')
                       else (seed['goal'],)) + ('none',):
            self.goal.addItem(GOALS[choice], choice)
        grid.addWidget(QLabel('体力安排'),0,0)
        grid.addWidget(self.goal,0,1,1,2)
        self.help = message()
        grid.addWidget(self.help,1,1,1,2)
        grid.addWidget(QLabel('其他任务'),2,0,Qt.AlignTop)
        self.tasks = {}
        for i,(field,caption) in enumerate(task_names(key).items()):
            item = self.tasks[field] = Tick(caption)
            item.setAccessibleName(NAMES[key]+caption)
            grid.addWidget(item,2+i//2,1+i%2)
            item.toggled.connect(changed)
        grid.setColumnStretch(1,1)
        grid.setColumnStretch(2,1)
        self.timing = QFrame()
        timebar = QHBoxLayout(self.timing)
        timebar.setContentsMargins(0,3,0,0)
        self.start = QTimeEdit()
        self.start.setDisplayFormat('HH:mm')
        self.start.setAccessibleName(NAMES[key]+'偏好时间')
        self.window_minutes = QSpinBox()
        self.window_minutes.setRange(1,120)
        self.window_minutes.setSuffix(' 分钟')
        self.window_minutes.setAccessibleName(NAMES[key]+'允许开始的时长')
        for w in (QLabel('希望开始'),self.start,QLabel('允许延后'),self.window_minutes):
            timebar.addWidget(w)
        timebar.addStretch()
        timebar.addWidget(message('仅记录，不会定时启动'))
        grid.addWidget(self.timing,6,0,1,3)
        self.timing.hide()
        box.addWidget(self.options)
        box.addStretch()
        # Excluded accounts may still be configured; only inclusion controls saving to the queue.
        self.included.toggled.connect(changed)
        self.start.timeChanged.connect(changed)
        self.window_minutes.valueChanged.connect(changed)
        self.goal.currentIndexChanged.connect(changed)
        self.install(seed)

    def install(self, row):
        super().install(row)
        self.options.setEnabled(True)
        self.update_note()

    def update_note(self):
        active = self.included.isChecked()
        self.summary.setText('使用下方设置' if active else '跳过此号，保留设置')
        self.help.setText(GOAL_HELP[self.goal.currentData()])
        self.goal.setToolTip(self.goal.currentText())

    def toggle_timing(self):
        show = self.timing.isHidden()
        self.timing.setVisible(show)
        self.more.setText('收起时间' if show else '时间偏好')


def describe_slot(r,day):
    if not r['included']:
        return '未加入'
    key = r['slot']
    parts = []
    weekday = datetime.strptime(day,'%Y%m%d').weekday()
    for field,name in task_names(key).items():
        if not r[field]:
            continue
        if field=='home':
            name = {0:'尘歌壶含周一制作、采购',2:'尘歌壶收取',5:'尘歌壶收取'}.get(weekday,'尘歌壶今日跳过')
        parts.append(name)
    return '  ·  '.join(parts) if parts else ('只用体力' if r['goal']!='none' else '未选任务，请修改此号')


def milestones(key, rows):
    """Only positive checks count. Never present a click or a clean exit as a claim."""
    field = 'action' if key=='sr' else 'event'
    events = {r[field] for r in rows}
    if key=='sr':
        items = {r.get('item'): r.get('status') for r in rows if r[field]=='item_receipt'}
        done = [name for k,name in (('battle','战斗'),('commission','委托'),('daily','实训'),
                                    ('pass_rewards','勋礼'),('mail','邮件')) if items.get(k)=='confirmed']
        if items.get('event_cards')=='confirmed':
            done.append('活动概览')
        if items.get('mail')=='none':
            done.append('邮件暂无可领')
    else:
        checks = (('store_verified','录像店'),('scratch_verified','刮卡'),('coffee_verified','咖啡'),
                  ('daily_checked','活跃度'),('growth_checked','城募任务'),('levels_checked','城募检查'),('mail_checked','邮件检查'),
                  ('events_checked','活动概览')) if key=='zzz' else (
                  ('crafted','合成'),('commission_verified','委托'),('expedition_verified','派遣'),
                  ('bp_jobs_verified','纪行任务'),('bp_free_verified','免费纪行'),('bp_levels_empty','纪行暂无可领'),
                  ('mail_rewards_verified','邮件'),('empty_mail','邮箱为空'),
                  ('jar_verified','宝钱'),('stage2_verified','奇域结算'))
        done = [name for evt,name in checks if evt in events]
        if key=='zzz' and 'patrol_clear' in events:
            done.insert(3, '巡防 %d 场'%sum(r[field]=='patrol_clear' for r in rows))
        if key.startswith('gi_') and 'loot_verified' in events:
            done.append('浓缩掉落 %d 次'%sum(r[field]=='loot_verified' for r in rows))
    return '  ·  '.join(done) if done else '暂无分项确认'


class GamePanel(QWidget):
    def __init__(self, folder, *, root=ROOT):
        super().__init__()
        self.path = Path(folder)/'daily_profiles.json'
        self.root = root
        self.busy = True
        self.broken = False
        self.baseline = None
        self.saved_bytes = None
        self.undo = None
        self._cache = {}
        self._today = None
        self.current_status={}
        self.setObjectName('daily')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(10)
        line = QHBoxLayout()
        self.modes = QButtonGroup(self)
        for i,name in enumerate(('账号设置','计划预览','执行记录')):
            b = QPushButton(name)
            b.setObjectName('segment')
            b.setCheckable(True)
            self.modes.addButton(b,i)
            line.addWidget(b)
        self.modes.button(0).setChecked(True)
        line.addStretch(1)
        self.reload_btn = button('重新读取', self.ask_reload, 'ghost')
        self.save_btn = button('保存计划',self.save,'primary')
        from PySide6.QtGui import QShortcut,QKeySequence
        self.shortcut=QShortcut(QKeySequence('Ctrl+S'),self)
        self.shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.shortcut.activated.connect(self.save_btn.click)
        self.save_btn.setToolTip('保存四个账号的设置  Ctrl + S')
        line.addWidget(self.reload_btn)
        line.addWidget(self.save_btn)
        layout.addLayout(line)
        self.pages = SectionStack()
        layout.addWidget(self.pages)
        self.modes.idClicked.connect(self.open_mode)
        self.tabs = QTabWidget()
        self.tabs.setObjectName('accounts')
        self.tabs.tabBar().setDrawBase(False)
        self.tabs.tabBar().setExpanding(True)
        self.tabs.setUsesScrollButtons(True)
        self.forms = {}
        self.info = message()
        plan = Card('清理范围')
        self.count = QLabel()
        plan.header.addWidget(self.count)
        self.batch_buttons = []
        for name,mode in (('全选','all'),('仅此号','one'),('全不选','off'),('撤销','undo')):
            b = button(name,lambda m=mode:self.batch(m),'ghost')
            b.setAccessibleName('账号范围'+name)
            plan.header.addWidget(b)
            self.batch_buttons.append(b)
        self.undo_btn = self.batch_buttons[-1]
        self.undo_btn.setEnabled(False)
        plan.box.addWidget(self.tabs)
        self.quick=QFrame()
        self.quick.setObjectName('summaryStrip')
        quick=QHBoxLayout(self.quick)
        quick.setContentsMargins(10,2,5,2)
        self.latest=message()
        quick.addWidget(self.latest,1)
        quick.addWidget(button('查看记录',self.today_status,'ghost'))
        plan.box.addWidget(self.quick)
        self.plan_card = plan
        self.pages.addWidget(plan)
        for slot,title in NAMES.items():
            seed = next(x for x in defaults() if x['slot']==slot)
            form = Form(seed,self.changed)
            self.forms[slot] = form
            form.presets.activated.connect(lambda idx,key=slot:self.preset(key,idx))
            self.tabs.addTab(form,title)
        self.tabs.currentChanged.connect(lambda *_: self.update_summary())
        self.preview = Card('按游戏日预览')
        self.preview_day = ArrowCombo()
        self.preview_day.setAccessibleName('预览游戏日')
        self.preview_day.currentIndexChanged.connect(lambda *_:self.update_summary())
        self.preview.header.addWidget(self.preview_day)
        self.preview_rows = {}
        self.preview_goals = {}
        for k,name in NAMES.items():
            item=QWidget()
            lines=QVBoxLayout(item)
            lines.setContentsMargins(0,3,0,3)
            lines.setSpacing(3)
            goal=message()
            goal.setObjectName('label')
            lab=message()
            lines.addWidget(goal)
            lines.addWidget(lab)
            self.preview_rows[k]=lab
            self.preview_goals[k]=goal
            jump=button(name,lambda key=k:self.edit_slot(key))
            jump.setFixedWidth(91)
            jump.setToolTip('修改'+name+'的设置')
            row(self.preview,jump,item).setStretch(1,1)
        self.preview_note = message()
        self.preview.box.addWidget(self.preview_note)
        self.pages.addWidget(self.preview)
        status = Card('执行记录')
        self.day = ArrowCombo()
        self.day.setAccessibleName('按游戏日查看执行记录')
        self.day.currentIndexChanged.connect(lambda *_:self.refresh(force=True))
        status.header.addWidget(self.day)
        status.header.addWidget(button('刷新',lambda:self.refresh(force=True),'ghost'))
        self.labels, self.details = {}, {}
        grid = QGridLayout()
        grid.setVerticalSpacing(7)
        status.box.addLayout(grid)
        for i,(k,name) in enumerate(NAMES.items()):
            lab,stamp = QLabel(),message()
            self.labels[k]=(lab,stamp)
            self.details[k]=message()
            grid.addWidget(button(name,lambda key=k:self.edit_slot(key),'ghost'),i*2,0,Qt.AlignLeft)
            grid.addWidget(lab,i*2,1,Qt.AlignLeft)
            grid.addWidget(stamp,i*2,2,Qt.AlignRight)
            grid.addWidget(self.details[k],i*2+1,1,1,2)
        grid.setColumnStretch(1,1)
        status.box.addWidget(message('北京时间 04:00 换日。仅列有回执的分项，退出或切号不代表已领完全部奖励。'))
        self.pages.addWidget(status)
        for c in (status, self.preview, plan):
            c.box.setContentsMargins(16,12,16,13)
            c.box.setSpacing(8)

        self.pages.currentChanged.connect(self.resize_page)
        layout.addWidget(self.info)
        self.reload()
        self.clock=QTimer(self)
        self.clock.setInterval(3500)
        self.clock.timeout.connect(self.refresh)
        self.refresh(force=True)

    def resize_page(self,*_):
        self.pages.updateGeometry()

    def open_mode(self,idx):
        if type(idx) is not int or not 0<=idx<self.pages.count():return
        self.modes.button(idx).setChecked(True)
        self.pages.setCurrentIndex(idx)
        if idx!=1:self.refresh(force=True)
        if idx!=2:self.update_summary()
        self.resize_page()

    def today_status(self):
        self.day.setCurrentIndex(0)
        self.open_mode(2)

    def update_latest(self):
        key=self.tabs.currentWidget().slot
        note,stamp=self.current_status.get(key,('暂无记录','—'))
        self.latest.setText('今日 · '+NAMES[key]+'   '+note+('   '+stamp if stamp!='—' else ''))

    def edit_slot(self,key):
        self.tabs.setCurrentWidget(self.forms[key])
        self.open_mode(0)

    def showEvent(self,event):
        super().showEvent(event)
        self.refresh()
        self.clock.start()
        self.resize_page()

    def hideEvent(self,event):
        self.clock.stop()
        super().hideEvent(event)

    def refresh(self,*_,force=False):
        today=game_day()
        if self._today!=today:
            self._today=today
            self.day.blockSignals(True)
            self.day.clear()
            for i in range(7):
                date=datetime.strptime(today,'%Y%m%d')-timedelta(days=i)
                self.day.addItem(('今天 · ' if not i else '昨天 · ' if i==1 else '')+
                                 date.strftime('%m 月 %d 日'),date.strftime('%Y%m%d'))
            self.day.blockSignals(False)
            self.preview_day.blockSignals(True)
            self.preview_day.clear()
            for i in range(7):
                when=datetime.strptime(today,'%Y%m%d')+timedelta(days=i)
                caption=('今天 · ' if not i else '')+when.strftime('%m 月 %d 日')+'  周'+'一二三四五六日'[when.weekday()]
                self.preview_day.addItem(caption,when.strftime('%Y%m%d'))
            self.preview_day.blockSignals(False)
            self._cache.clear()
            self.update_summary()
        day=self.day.currentData() if self.pages.currentIndex()==2 else today
        if self.pages.currentIndex()==1 and not force:
            return
        for key,(lab,stamp) in self.labels.items():
            path=ledger(key,day,self.root)
            try:
                st=path.stat()
                sig=day,st.st_size,st.st_mtime_ns
                if not force and self._cache.get(key)==sig:continue
                rows=load_receipts(key,day,self.root)
                kind,note,t=progress(key,day,self.root,records=rows)
                detail=milestones(key,rows)
                self._cache[key]=sig
            except FileNotFoundError:
                self._cache.pop(key,None)
                kind,note,t,detail='idle','暂无记录','—',''
            except (ValueError,KeyError,TypeError,OSError,RecursionError,OverflowError):
                self._cache.pop(key,None)
                kind,note,t,detail='err','记录待复核','—','不能确认进度，请先核对本地记录。'
            badge(lab,kind,note)
            stamp.setText(t)
            self.details[key].setText(detail)
            self.details[key].setVisible(bool(detail))
            if day==today:self.current_status[key]=(note,t)
        self.update_latest()

    def rows(self):
        return [self.forms[r['slot']].row() for r in defaults()]

    def dirty(self):
        return self.baseline is not None and self.rows()!=self.baseline

    def preset(self,key,idx):
        if self.broken:return
        form=self.forms[key]
        mode=form.presets.itemData(idx)
        form.presets.setCurrentIndex(0)
        if not mode:return
        saved=next(x for x in self.baseline if x['slot']==key)
        r=form.row()
        if mode=='restore':
            r=saved
        else:
            if mode=='rewards':
                r['goal']='none'
            elif r['goal']=='none':
                r['goal']=form.goal.itemData(0)
            for field in form.tasks:
                r[field]=mode=='all' or (mode=='rewards' and field in ('pass_mail','events'))
        self.busy=True
        try:
            form.install(r)
        finally:
            self.busy=False
        self.changed()
        note='已恢复此号上次保存的设置。' if mode=='restore' else '仅更新此号选项。'
        self.info.setText(note+('此号仍未加入计划。' if not r['included'] else '')+
                          ('修改尚未保存。' if self.dirty() else ''))

    def batch(self,mode):
        if self.broken:return
        if mode=='undo' and self.undo is None:return
        before={k:f.included.isChecked() for k,f in self.forms.items()}
        self.busy=True
        try:
            for k,form in self.forms.items():
                on=self.undo[k] if mode=='undo' else mode=='all' or (mode=='one' and form is self.tabs.currentWidget())
                form.included.setChecked(on)
            self.undo=None if mode=='undo' else before
            self.undo_btn.setEnabled(self.undo is not None)
        finally:
            self.busy=False
        self.changed()

    def update_summary(self):
        if self.busy or self.broken:return
        rows=self.rows()
        today=self.preview_day.currentData() or game_day()
        total=sum(r['included'] for r in rows)
        badge(self.count,'ok' if total else 'idle',f'已选 {total} / 4')
        for idx,(k,f) in enumerate(self.forms.items()):
            f.update_note()
            self.tabs.setTabText(idx,NAMES[k]+(' · 已选' if f.included.isChecked() else ''))
            self.tabs.setTabToolTip(idx,NAMES[k]+(' · 已加入' if f.included.isChecked() else ' · 跳过'))
        self.update_latest()
        for r in rows:
            title=self.preview_goals[r['slot']]
            hh,mm=divmod(r['start'],60)
            title.setText(f"{hh:02}:{mm:02}   {GOALS[r['goal']]}" if r['included'] else '未加入计划')
            title.setToolTip(f"时间偏好，可延后 {r['window']} 分钟。不会自动启动。" if r['included'] else '点左侧账号名可修改')
            lab=self.preview_rows[r['slot']]
            lab.setText(describe_slot(r,today))
            lab.setVisible(r['included'])
        issue=''
        try:
            allowed=scopes(rows,datetime.strptime(today,'%Y%m%d').date().isoformat())
            if (any(r['slot'].startswith('gi_') and r['included'] and r['goal'] in ('gi_auto','gi_artifact') for r in rows)):
                issue='圣遗物本暂不能自动刷。'
            if sum(bool(allowed[k]) for k in ('gi_a','gi_b'))==1:
                issue+='原神只选了一个号，将跳过切号。'
        except ValueError as exc:
            issue=str(exc)
        extra=[]
        if any(r['slot']=='sr' and r['goal']=='sr_training' and r['included'] for r in rows):
            extra.append('崩铁开战前仍需确认波数。')
        if datetime.strptime(today,'%Y%m%d').weekday()==0 and any(r['home'] and r['included'] for r in rows):
            extra.append('尘歌壶制作和采购需本人确认。')
        self.preview_note.setText(('以上是时间偏好，不会自动启动。'+issue+''.join(extra)) if total else
                                  '点左侧账号名，勾选「加入计划」后再来预览。')
        self.save_btn.setEnabled(self.dirty() or not self.path.exists())
        self.save_btn.setText('保存修改' if self.dirty() else '保存计划')
        self.resize_page()

    def changed(self,*_):
        if self.busy or self.broken:return
        self.update_summary()
        self.info.setText(('有修改未保存。' if self.dirty() else '')+
                          '保存只更新四个账号的计划。查看进度请点「执行记录」。')

    def ask_reload(self):
        if self.dirty() and QMessageBox.question(self,'重新读取','放弃四个账号尚未保存的修改？',
            QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        self.reload()

    def reload(self):
        self.busy=True
        try:
            self.saved_bytes=None
            rows=defaults()
            if self.path.exists():
                if self.path.stat().st_size>32768:raise ValueError
                self.saved_bytes=self.path.read_bytes()
                rows=validate(json.loads(self.saved_bytes.decode('utf-8-sig')))
            for r in rows:self.forms[r['slot']].install(r)
            self.baseline=rows
            self.undo=None
            self.undo_btn.setEnabled(False)
            self.broken=False
            self.info.setText('保存只更新账号计划。查看进度请点「执行记录」。' if self.saved_bytes is not None else
                              '先勾选「加入计划」或点「全选」，再保存。保存不会启动游戏。')
        except (OSError,ValueError,TypeError,KeyError,RecursionError):
            self.broken=True
            self.info.setText('无法读取计划，已暂停保存。请检查文件后点「重新读取」。')
        finally:
            self.busy=False
            self.save_btn.setEnabled(not self.broken)
            for page in (self.plan_card,self.preview):page.setEnabled(not self.broken)
            self.update_summary()

    def save(self):
        if self.broken:return
        for r in self.rows():
            if r['included'] and r['goal']=='none' and not any(r[key] for key in self.forms[r['slot']].tasks):
                self.edit_slot(r['slot'])
                self.info.setText(NAMES[r['slot']]+'还没有安排。请至少选择一项任务，或取消「加入计划」。')
                self.forms[r['slot']].goal.setFocus()
                return
        tmp=None
        try:
            rows=validate(self.rows())
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False,mode='w',encoding='utf8') as f:
                tmp=Path(f.name)
                json.dump(rows,f,ensure_ascii=False,indent=2)
                f.flush()
                os.fsync(f.fileno())
            if load_plan(tmp)!=rows:raise ValueError('未通过保存校验，已保留原计划。')
            if self.path.exists() and self.path.stat().st_size>32768:raise ValueError('原计划异常，先重新读取。')
            if (self.path.read_bytes() if self.path.exists() else None)!=self.saved_bytes:
                self.info.setText('其他窗口已修改计划。保留了你的输入，请核对后再重新读取。')
                return
            os.replace(tmp,self.path)
            self.saved_bytes=self.path.read_bytes()
            if load_plan(self.path)!=rows:raise ValueError('读回结果不一致，请重新读取。')
            self.baseline=rows
            self.undo=None
            self.undo_btn.setEnabled(False)
            self.update_summary()
            self.info.setText('已保存并核对 · 已选 %d 个账号 · 不会自动启动游戏'%sum(x['included'] for x in rows))
        except ValueError as exc:self.info.setText(str(exc))
        except OSError:self.info.setText('未能确认保存结果，请检查目录权限后重新读取。')
        finally:
            if tmp:tmp.unlink(missing_ok=True)
