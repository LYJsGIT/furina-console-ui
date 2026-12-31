"""Role editor and local book. Never put local search results on the conversation transcript."""
from contextlib import contextmanager
from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QButtonGroup,
                               QLineEdit, QLabel, QSizePolicy, QMessageBox)
from legacy_ui import SectionStack
from panels import ArrowCombo, button, row, Card, message, badge, Tick
from PySide6.QtWidgets import QDialog, QPlainTextEdit
from memory_book import Book, KIND, role_key, normalized, Hit, digest

SOURCES={'persona':'基础人设','lore':'角色背景','archive':'旧对话'}
MODES={'role':'基础人设和角色背景','dialogue':'对话记忆','approved':'都参考'}


class ChoiceTabs(QWidget):
    """Three visible, keyboard-accessible choices. Programmatic refresh never activates one."""
    currentIndexChanged=Signal(int)
    activated=Signal(int)

    def __init__(self,values,style):
        super().__init__()
        self.values=list(values)
        self.group=QButtonGroup(self)
        line=QHBoxLayout(self)
        line.setContentsMargins(0,0,0,0)
        line.setSpacing(7)
        for i,(key,caption) in enumerate(values.items()):
            btn=QPushButton(caption)
            btn.setCheckable(True)
            btn.setAccessibleName(caption)
            btn.setObjectName(style)
            self.group.addButton(btn,i)
            line.addWidget(btn,1 if style=='memoryMode' else 0)
        if style!='memoryMode':line.addStretch()
        self._index=-1
        self.group.idClicked.connect(self._choose)

    def count(self):return len(self.values)

    def findData(self,key):
        return self.values.index(key) if key in self.values else -1

    def currentIndex(self):return self._index

    def currentData(self):
        return self.values[self._index] if self._index>=0 else 'local'

    def setCurrentIndex(self,i):
        if not -1<=i<len(self.values):return
        old=self._index
        self._index=i
        if i<0:
            self.group.setExclusive(False)
            for btn in self.group.buttons():btn.setChecked(False)
            self.group.setExclusive(True)
        else:self.group.button(i).setChecked(True)
        if i!=old:self.currentIndexChanged.emit(i)

    def _choose(self,i):
        self.setCurrentIndex(i)
        self.activated.emit(i)


class RoleDesk(QWidget):
    def __init__(self, owner, cards, *, book=None):
        super().__init__()
        self.owner=owner
        self.book=book or Book(owner.store.folder,owner.store.data)
        self._memory_editor=None
        self._memory_revision=object()
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(10)
        buttons=QHBoxLayout()
        self.group=QButtonGroup(self)
        for i,caption in enumerate(('角色设定','长期记忆','记一条')):
            b=QPushButton(caption)
            b.setCheckable(True)
            b.setObjectName('segment')
            self.group.addButton(b,i)
            buttons.addWidget(b)
        self.group.idClicked.connect(self.select_tab)
        buttons.addStretch()
        buttons.addWidget(button('回到对话',owner.goto_chat,'ghost'))
        root.addLayout(buttons)
        self.pages=SectionStack()
        root.addWidget(self.pages)
        editor=QWidget()
        edit=QVBoxLayout(editor)
        edit.setContentsMargins(0,0,0,0)
        edit.setSpacing(10)
        for c in cards:edit.addWidget(c)
        self.pages.addWidget(editor)
        library=QWidget()
        column=self.library_column=QVBoxLayout(library)
        column.setContentsMargins(0,0,0,0)
        column.setSpacing(10)
        permission=Card('对话如何使用记忆')
        self.mode=ChoiceTabs(MODES,'memoryMode')
        self.mode.setAccessibleName('选择回答时参考的内容')
        self.apply_btn=button('暂停引用',self._apply_or_pause,'ghost')
        permission.header.addWidget(self.apply_btn)
        self.mode_hint=message()
        permission.box.addWidget(self.mode)
        permission.box.addWidget(self.mode_hint)
        self.mode.activated.connect(self.apply)
        column.addWidget(permission)
        card=Card('在本机查看资料')
        for one in (permission,card):
            one.box.setContentsMargins(16,11,16,12)
            one.box.setSpacing(7)
        self.summary=QLabel()
        card.header.addWidget(self.summary)
        self.clear_btn=button('清空长期记忆',self.clear_long_term,'danger')
        self.clear_btn.setToolTip('仅清空本角色的旧对话片段和手记，保留基础人设和角色背景。')
        card.header.addWidget(self.clear_btn)
        self.erase_hint=message()
        self.erase_hint.hide()
        card.box.addWidget(self.erase_hint)
        self.source=ChoiceTabs(SOURCES,'memorySource')
        self.source.setAccessibleName('只在本机查看，不更改对话范围')
        card.box.addWidget(self.source)
        self.query=QLineEdit()
        self.query.setClearButtonEnabled(True)
        self.query.setMaxLength(100)
        self.query.setAccessibleName('本机搜索关键词')
        self.query.returnPressed.connect(self.search)
        self.search_btn=button('本机查询',self.search,'primary')
        self.hand_only=Tick('只看手记')
        self.hand_only.toggled.connect(self._filter_changed)
        row(card,self.query,self.hand_only,self.search_btn).setStretch(0,1)
        self.explain=message()
        self.pick=button('筛选称呼和偏好',lambda:self.search(review=True),'ghost')
        self.pick.setToolTip('只在本机筛选，不判断说话人，不自动保存。')
        self._review=False
        self._result_epoch=object()
        row(card,self.explain,self.pick).setStretch(0,1)
        self.results=QVBoxLayout()
        self._limit=8
        card.box.addLayout(self.results)
        self.more_btn=button("查看更多",self.more,"ghost")
        self.more_btn.hide()
        card.box.addWidget(self.more_btn)
        self.feedback=message()
        card.box.addWidget(self.feedback)
        column.addWidget(card)
        self.source.setCurrentIndex(self.source.findData('archive'))
        self.source.currentIndexChanged.connect(self.source_changed)
        self.source.activated.connect(self.view_source)
        self.query.textChanged.connect(self.clear_results)
        self.pages.addWidget(library)

        add=Card('记一条','手记由你确认。回答相关问题时，优先参考手记。')
        self.kind=ArrowCombo()
        for k,name in KIND.items():self.kind.addItem(name,k)
        self.kind.setAccessibleName('这条记忆的保留方式')
        self.kind_hint=message()
        row(add,self.kind,self.kind_hint).setStretch(1,1)
        self.note=QLineEdit()
        self.note.textChanged.connect(self._memory_changed)
        self.note.setAccessibleName('新记忆')
        self.note.setMaxLength(300)
        self.note.setPlaceholderText('例如：我喜欢喝茉莉花茶。请勿输入密码或密钥。')
        add.box.addWidget(self.note)
        self.only_local=Tick('只在本机查询，不随对话发送')
        add.box.addWidget(self.only_local)
        self.note_hint=message('未勾选时，选择「对话记忆」或「都参考」时按需引用。')
        add.box.addWidget(self.note_hint)
        row(add,button('保存到本机',self.add,'primary'),button('管理手记',self.manage,'ghost'),None)
        self.kind.currentIndexChanged.connect(self.kind_changed)
        self.kind_changed()
        self.pages.addWidget(add)
        self.source_changed()
        self.open(0)

    def _memory_changed(self,*_):
        # A switch waiting for QQ to stop must also see edits which have since closed.
        self._memory_revision=object()

    def _current_book(self,book):
        try:
            return (not getattr(self.owner,'shutdown',False)
                    and self.book is book and book.role==role_key(self.owner.store.data))
        except Exception:
            return False

    def _result_action(self,action,value):
        # A result widget can outlive clear_results() until Qt processes deleteLater.
        book=self.book
        epoch=self._result_epoch
        def invoke():
            if self._current_book(book) and self._result_epoch is epoch:
                action(value)
        return invoke

    @contextmanager
    def _memory_dialog(self,book):
        # Both exec() and question() can run the asyncio timer inside a nested Qt loop.
        ticket=object()
        stamp=getattr(self.owner,'_preset_stamp',None)
        self._memory_editor=ticket
        self._memory_changed()
        def current():
            return (self._memory_editor is ticket and self._current_book(book)
                    and getattr(self.owner,'_preset_stamp',None) is stamp)
        try:
            yield current
        finally:
            self._memory_editor=None

    def kind_changed(self,*_):
        self.kind_hint.setText({
            'preference':'长期保留，直到你手动删除。',
            'state':'仅当天有效，北京时间零点过期。',
            'event':'重要度每 14 天减半，仍可手动搜索。'
        }[self.kind.currentData()])

    def select_tab(self,i):
        self.open(i)
        if i==1:
            # Never reveal an old conversation on navigation alone.
            self.choose_source('archive')

    def _erase_notice(self,text):
        self.erase_hint.setText(text)
        self.erase_hint.setVisible(bool(text))
        self.resize_page()

    def _can_clear(self,book):
        if not self._current_book(book) or book.error:
            return False
        if any(getattr(self.owner,key,False) for key in ('busy','capturing','recognizing')):
            return False
        return not (getattr(self.owner,'_qq_book_scope',None) is not None
                    and (getattr(self.owner,'_qq_job',None) or getattr(self.owner,'_qq_drain',None)))

    def confirm_clear(self,text):
        dialog=QMessageBox(QMessageBox.Warning,'清空当前角色的长期记忆？',text,
                           QMessageBox.Yes|QMessageBox.No,self)
        dialog.button(QMessageBox.No).setText('取消')
        dialog.button(QMessageBox.Yes).setText('确认清空' if self.clear_btn.text()=='清空长期记忆' else '重试删除')
        dialog.setDefaultButton(QMessageBox.No)
        dialog.setEscapeButton(QMessageBox.No)
        result=dialog.exec()
        dialog.deleteLater()
        return result==QMessageBox.Yes

    def clear_long_term(self):
        book=self.book
        if self._memory_editor is not None or not self._can_clear(book):
            return self._erase_notice('正在处理请求。请先停止对话、录音或 QQ 引用，再试一次。')
        archived=book.info.get('archive',0)
        count=len(book.state['notes'])
        if not (count or archived or book.erase_pending):
            return self._erase_notice('本角色的长期记忆已为空。')
        if getattr(self.owner,'persona',None) is not None and self.owner.persona.toPlainText().strip()!=self.owner.store.data['persona']:
            return self._erase_notice('人设尚未保存。请先确认要使用的角色，再清空记忆。')
        current_persona=self.owner.persona.toPlainText()
        state=book._state_version
        text=(f'只清空当前角色在新版中的 {archived} 条旧对话片段和 {count} 条保存的记忆（含已过期项）。'
              if count or archived else '重试删除上次未能移除的本机归档。')
        text+='\n\n基础人设、背景资料、其他角色、当前对话、QQ 聊天记录和旧版原文件均保留。此操作无法在新版撤销。'
        with self._memory_dialog(book) as current:
            if not self.confirm_clear(text):return
            if (not current() or self.owner.persona.toPlainText()!=current_persona
                    or state!=book._state_version or not self._can_clear(book)):
                return self._erase_notice('角色或记忆状态已经变化，未清空。请重新核对。')
            try:
                complete=book.clear_long_term()
            except Exception:
                return self._erase_notice('清空失败，未改动长期记忆。请检查本机文件权限或重开控制台后再试。')
        self.close_search()
        self.owner.show_reference()
        self.owner.on_book_change()
        self.refresh()
        self._erase_notice('已清空本角色的长期记忆。基础人设和背景资料已保留。' if complete else
                           '已停止引用并清空条目，归档文件仍被占用。请释放占用后重试删除。')

    def manage(self):
        self.open(1)
        self.choose_source('notes')
        self.query.clear()
        self.search()

    def open(self,i):
        if i!=1:self.close_search()
        self.pages.setCurrentIndex(i)
        self.group.button(i).setChecked(True)
        self.resize_page()
        self.refresh()

    def resize_page(self,*_):
        self.pages.updateGeometry()

    def close_search(self):
        self.clear_results()
        self.query.clear()
        self.book.clear_private_view()

    def hideEvent(self,event):
        self.close_search()
        super().hideEvent(event)

    def showEvent(self,event):
        super().showEvent(event)
        self.refresh()

    def _source_key(self):
        if self.source.currentData()=='archive' and self.hand_only.isChecked():return 'notes'
        return self.source.currentData()

    def choose_source(self,key):
        self.source.setCurrentIndex(self.source.findData('archive' if key=='notes' else key))
        self.hand_only.setChecked(key=='notes')

    def _filter_changed(self,*_):
        self.close_search()
        self._source_hint()

    def source_changed(self,*_):
        self.close_search()
        if self.source.currentData()!='archive':self.hand_only.setChecked(False)
        self._source_hint()
        self.refresh()

    def _source_hint(self):
        key=self._source_key()
        self.hand_only.setVisible(key in ('archive','notes') and (bool(self.book.notes()) or key=='notes'))
        self.pick.setVisible(key=='archive' and bool(self.book.info.get('archive')))
        self.query.setPlaceholderText({'persona':'查找基础人设中的文字','lore':'例如，歌剧院、沙龙成员',
            'archive':'输入关键词，或留空查看旧对话','notes':'留空可查看已保存的手记'}[key])
        self.explain.setText({'persona':'这里查看已保存的人设。要修改，请到「角色设定」。',
            'lore':'查询已保存的背景段落。要编辑全文，请到「角色设定」。',
            'archive':'查询只在本机进行。旧片段可能来自你或桌宠。' if self.book.info.get('archive') else '暂无旧对话。可点上方「记一条」添加手记。',
            'notes':'这里可以编辑、置顶或删除你确认过的内容。'}[key])

    def view_source(self,*_):
        if self._source_key() in ('persona','lore'):
            self.search()

    def refresh(self):
        if self.book.role!=role_key(self.owner.store.data):
            self._memory_changed()
            self.close_search()
            self.note.clear()
            self.only_local.setChecked(False)
            self.note_hint.clear()
            self._erase_notice('')
            self.book=Book(self.owner.store.folder,self.owner.store.data)
            self.choose_source('archive')
        b=self.book
        self.clear_btn.setEnabled(not b.error and bool(b.info.get('archive') or b.state['notes'] or b.erase_pending))
        self.clear_btn.setText('重试删除归档' if b.erase_pending and not b.state['notes'] else '清空长期记忆')
        if b.erase_pending:
            self._erase_notice('归档已停用，但文件未删除。请检查占用后重试。')
        elif b.state['notes'] and self.erase_hint.text().startswith('已清空'):
            self._erase_notice('')
        if b.error:
            badge(self.summary,'err','记忆库不可用')
        else:
            badge(self.summary,'ok' if b.info.get('archive') or b.notes() else 'idle',
                  '已导入 %d 条  ·  手记 %d 条'%(b.info.get('archive',0),len(b.notes())))
        self._source_hint()
        current=b.mode(self.owner.store.chat())
        self.mode.setCurrentIndex(self.mode.findData(current))
        self.apply_btn.setText('模型设置' if not self.owner.store.chat() else '暂停引用')
        self.apply_btn.setEnabled(not b.error and (current!='local' or not self.owner.store.chat()))
        hint={'local':'未启用资料引用。只使用基础人设。点上方任一选项启用，切换会自动保存。',
              'role':'只参考基础人设和相关背景段落，不引用旧对话或手记。',
              'dialogue':'只参考相关旧对话或手记，不带入基础人设和角色背景。',
              'approved':'使用基础人设，按需各取一段角色背景和一条对话记忆。'}[current]
        if current in ('dialogue','approved'):
            if b.info.get('archive') and not b.can_share_archive(self.owner.store.chat()):
                hint+=' 当前只引用已确认的手记。再点一次可授权旧对话。'
            elif b.can_share_archive(self.owner.store.chat()):
                hint+=' 旧对话只发送相关片段，不发送整库。'
            elif not b.notes():
                hint+=' 暂无可引用的对话记忆。'
        self.mode_hint.setText(hint)
        if hasattr(self.owner,'memory_link'):
            self.owner.memory_link.setText('记忆 · 本机' if current=='local' else '记忆 · 已启用')
            self.owner.memory_link.setToolTip('查看本机资料和回答时的参考范围')
            if b.error:self.owner.memory_link.setText('记忆 · 待检查')
        if b.error:
            self.mode_hint.setText('无法读取本机资料，已停用引用。文字聊天仍可使用。')

    def mode_changed(self,*_):
        # Compatibility for programmatic integrations. A physical tab click applies directly.
        if self.mode.currentData()!=self.book.mode(self.owner.store.chat()):
            self.apply_btn.setEnabled(True)
            self.apply_btn.setText('保存选择')

    def _apply_or_pause(self):
        if not self.owner.store.chat():
            self.owner.nav.setCurrentRow(3)
            return
        if self.book.mode(self.owner.store.chat())==self.mode.currentData():
            self.mode.setCurrentIndex(-1)
        self.apply()

    def apply(self,*_):
        profile=self.owner.store.chat()
        b=self.book
        key=self.mode.currentData()
        def stop(text):
            self.refresh()
            self.mode_hint.setText(text)
        if not self._current_book(b) or b.error or self._memory_editor is not None:
            return stop('资料已变化，请重新核对当前角色。')
        if any(getattr(self.owner,k,False) for k in ('busy','capturing','recognizing')):
            return stop('请先结束请求、收音或转写，再切换参考范围。')
        if key!='local' and not profile:
            return stop('请先点「模型设置」保存并启用对话模型。')
        target=b.recipient(profile)
        consent=None
        if key in ('approved','dialogue') and b.info.get('archive') and b.state.get('archive_consent')!=target:
            with self._memory_dialog(b) as available:
                yes=QMessageBox.question(self,'允许参考旧对话？',
                   '开启后，回答相关问题时可能向当前模型发送一条旧对话片段。旧对话可能包含私人内容。\n'
                   '未授权的其他模型和 QQ 私聊不会收到旧对话。可随时点「暂停引用」撤回。',
                   QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
                if yes!=QMessageBox.Yes:return stop('没有开启旧对话引用。原选择保留。')
                if (not available() or target!=b.recipient(self.owner.store.chat()) or self.owner.busy
                        or self.mode.currentData()!=key):
                    return stop('角色或模型已变化，请重新选择。')
                consent=True
        if key==b.mode(profile) and not consent:
            self.refresh()
            return
        try:
            b.set_mode(key,profile,share_archive=consent)
        except Exception:
            return stop('保存失败，原选择未变。请检查本机目录权限。')
        self.owner.on_book_change()
        self.owner.show_reference()
        self.owner._reference_boundary=len(self.owner.history)
        self.refresh()

    def clear_results(self,*_):
        self._result_epoch=object()
        self._review=False
        while self.results.count():
            item=self.results.takeAt(0)
            widget=item.widget()
            if widget:
                widget.hide()
                widget.deleteLater()
        self.more_btn.hide()
        self.feedback.clear()
        self.feedback.hide()

    def more(self):
        self.search(self._limit+8,review=self._review)

    def search(self,limit=None,*,review=False):
        self._limit=limit or (8 if self._source_key()=="notes" else 4)
        self.clear_results()
        q=self.query.text().strip()
        source=self._source_key()
        self.feedback.show()
        self._review=bool(review and source=='archive')
        try:
            if self.book.error:raise ValueError()
            if source=='persona':
                text=self.owner.store.data['persona']
                hits=[Hit(digest('persona',text),'persona',text,1)] if normalized(q) in normalized(text) else []
            elif source=='lore' and not q:
                hits=[Hit(digest('lore',t),'lore',t,1) for t in self.book.index('lore').rows[:self._limit+1]]
            elif source=='archive' and not q and not self._review:
                hits=self.book.browse_archive(self._limit+1)
            elif self._review:
                hits=self.book.review_candidates(q,limit=self._limit+1)
            else:hits=self.book.search(q,source,limit=self._limit+1)
        except Exception:
            self.feedback.setText('无法读取这个分区，请检查本机记忆文件。原文件未更改。')
            return
        if not hits:
            self.feedback.setText('未筛到明显的偏好表达。可改用关键词查询。' if self._review else '没有匹配的记录。换一个更具体的关键词试试。')
            return
        self.more_btn.setVisible(len(hits)>self._limit)
        hits=hits[:self._limit]
        for hit in hits:
            line=QWidget()
            box=QHBoxLayout(line)
            box.setContentsMargins(0,3,0,3)
            label=message((KIND[hit.source]+'  ·  ' if hit.source in KIND else '')+hit.text)
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            box.addWidget(label,1)
            if source=='archive':
                box.addWidget(button('整理为记忆',self._result_action(self.curate,hit.text),'ghost'))
            if source=='notes':
                current=next((n for n in self.book.notes() if n['key']==hit.key),None)
                if current:
                    prefix=('已置顶 · ' if current.get('pinned') else '')+('仅查询 · ' if current.get('muted') else '')
                    label.setText(prefix+label.text())
                box.addWidget(button('编辑',self._result_action(self.edit_note,hit.key),'ghost'))
                box.addWidget(button('删除',self._result_action(self.forget,hit.key),'danger'))
            self.results.addWidget(line)
        self.feedback.setText(('已显示 %d 条可能含称呼或偏好的片段。请核对说话人，未保存或发送。' if self._review else
                              '已显示 %d 条本机结果，未发送给模型。')%len(hits))
        self.resize_page()

    def curate(self,fragment):
        book=self.book
        if self._memory_editor is not None or not self._current_book(book):return
        if self.owner.busy:
            return self.feedback.setText('请先结束当前请求再整理。')
        dialog=QDialog(self)
        dialog.setWindowTitle('整理为记忆')
        dialog.resize(458,392)
        box=QVBoxLayout(dialog)
        box.setSpacing(9)
        box.addWidget(message('旧对话片段 · 只供核对，原文不会自动保存或发送。'))
        excerpt=QPlainTextEdit()
        excerpt.setReadOnly(True)
        excerpt.setPlainText(fragment)
        excerpt.setMaximumHeight(106)
        excerpt.setAccessibleName('原始片段')
        box.addWidget(excerpt)
        box.addWidget(message('核对说话人和时间后，写下你现在仍认可的内容。'))
        summary=QPlainTextEdit()
        summary.setPlaceholderText('例如，我偏好少糖饮品。最多 300 字，不含密码或密钥。')
        summary.setAccessibleName('确认后的记忆')
        summary.setTabChangesFocus(True)
        box.addWidget(summary)
        kind=ArrowCombo()
        for key in ('preference','event','state'):
            kind.addItem(KIND[key],key)
        kind.setAccessibleName('保留方式')
        muted=Tick('只在本机查询')
        muted.setChecked(True)
        line=QHBoxLayout()
        line.addWidget(kind)
        line.addWidget(muted)
        line.addStretch()
        box.addLayout(line)
        hint=message()
        box.addWidget(hint)
        def explain(*_):
            hint.setText('按今天的日期保存。以后可在「管理手记」里编辑。' if muted.isChecked()
                         else '启用「参考背景和我的记忆」后，这条新记忆可能随问题发给当前模型。')
        muted.toggled.connect(explain)
        explain()
        def commit():
            if not current():
                return hint.setText('角色已变化，未保存。请取消并回到原角色重新整理。')
            try:
                if not book.add(summary.toPlainText(),kind.currentData(),muted=muted.isChecked()):
                    return hint.setText('已有相同记忆。请在「管理手记」里检查。')
                if not muted.isChecked():self.owner.on_book_change()
            except ValueError:
                return hint.setText('请检查内容、长度及敏感字段。上限 160 条，满时请先清理。')
            except Exception:
                return hint.setText('保存失败，请检查本机目录权限。')
            dialog.accept()
        bar=QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button('取消',dialog.reject,'ghost'))
        save=button('保存到我的记忆',commit,'primary')
        bar.addWidget(save)
        box.addLayout(bar)
        summary.setFocus()
        with self._memory_dialog(book) as current:
            saved=dialog.exec()==QDialog.Accepted and current()
        if saved:
            self.refresh()
            self.feedback.setText('已保存你写的记忆。'+('仅供本机查询。' if muted.isChecked() else '已按引用设置生效。'))
        dialog.deleteLater()

    def edit_note(self,key):
        book=self.book
        if self._memory_editor is not None or not self._current_book(book):return
        item=next((n for n in book.notes() if n['key']==key),None)
        if not item:return self.search()
        if self.owner.busy:
            return self.feedback.setText('请先结束当前请求再编辑。')
        dialog=QDialog(self)
        dialog.setWindowTitle('编辑记忆')
        dialog.resize(420,280)
        box=QVBoxLayout(dialog)
        text=QPlainTextEdit()
        text.setPlainText(item['text'])
        text.setAccessibleName('修改记忆内容')
        box.addWidget(text)
        pinned=Tick('置顶，优先参考这条相关记忆')
        pinned.setChecked(bool(item.get('pinned')))
        muted=Tick('仅供本机查询，不随对话发送')
        muted.setChecked(bool(item.get('muted')))
        box.addWidget(pinned)
        box.addWidget(muted)
        hint=message('保留原记录的日期和有效期。已发送的消息不会改变。')
        box.addWidget(hint)
        def commit():
            if not current():
                return hint.setText('角色已变化，未修改。请取消并回到原角色重新编辑。')
            try:
                book.update(key,text.toPlainText(),pinned=pinned.isChecked(),muted=muted.isChecked())
                self.owner.on_book_change()
            except ValueError:
                hint.setText('请检查内容是否重复、包含敏感字段、已过期或超出 300 字。')
                return
            except Exception:
                hint.setText('未能保存，请检查本机目录权限。')
                return
            dialog.accept()
        bar=QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button('取消',dialog.reject,'ghost'))
        bar.addWidget(button('保存修改',commit,'primary'))
        box.addLayout(bar)
        with self._memory_dialog(book) as current:
            saved=dialog.exec()==QDialog.Accepted and current()
        if saved:
            self.owner.show_reference()
            self.search()
        dialog.deleteLater()

    def forget(self,key):
        book=self.book
        if self._memory_editor is not None or not self._current_book(book):return
        if self.owner.busy:
            return self.feedback.setText('请先结束当前请求再删除。')
        with self._memory_dialog(book) as current:
            if QMessageBox.question(self,'删除这条记忆？','删除后将无法在记忆库恢复。已发出的消息不变。',
                                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            if not current():
                self.feedback.show()
                return self.feedback.setText('角色已变化，未删除。请回到原角色重新确认。')
        try:
            book.forget(key)
            self.owner.on_book_change()
            self.owner.show_reference()
            self.search()
            self.refresh()
        except Exception:
            self.feedback.setText('删除失败，请检查本机目录权限。')

    def add(self):
        try:
            added=self.book.add(self.note.text(),self.kind.currentData(),muted=self.only_local.isChecked())
        except ValueError:
            self.note_hint.setText('请填写含关键词的简短内容，不含敏感字段。最多 160 条，满时请先删除旧条目。')
            return
        except Exception:
            self.note_hint.setText('保存失败，请检查本机目录权限。')
            return
        if added:self._erase_notice('')
        if added and not self.only_local.isChecked():self.owner.on_book_change()
        self.note.clear()
        hint='已加密保存，仅供本机查询。' if self.only_local.isChecked() else '已加密保存。可在「长期记忆」设置是否随问题发送。'
        self.note_hint.setText(hint if added else '已有相同内容，未重复保存。')
        self.refresh()
