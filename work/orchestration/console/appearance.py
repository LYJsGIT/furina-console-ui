"""Console-side appearance editor. Asset lookup and persistence belong to C3."""
from PySide6.QtWidgets import (QWidget,QLabel,QVBoxLayout,QFormLayout,QSpinBox,
                               QPushButton,QMessageBox,QComboBox,QHBoxLayout)


class Appearance:
    def __init__(self):
        self.rev=0
        self.renderer=None
        self.current=(500,100)
        self.switch=None

    def attach_skins(self,switch):
        if switch.fault or switch.active not in switch.catalog.cache:
            raise ValueError("restore required")
        self.attach(switch.renderer)
        self.switch=switch

    def attach(self,renderer):
        self.switch=None
        values=(renderer.valid_extent(renderer.extent),round(renderer.windowOpacity()*100))
        if not 1<=values[1]<=100:
            raise ValueError("opacity")
        self.renderer=renderer
        self.current=values
        self.rev+=1

    def apply(self,rev,extent,opacity):
        if type(rev) is not int or self.rev!=rev:
            return "stale"
        if (type(extent) is not int or not 10<=extent<=1000 or
            type(opacity) is not int or not 1<=opacity<=100):
            return "invalid"
        r=self.renderer
        if r:
            if r.closed or (r.extent,round(r.windowOpacity()*100))!=self.current:
                return "stale"
            try:
                r.set_extent(extent)
                r.setWindowOpacity(opacity/100)
                if r.extent!=extent or abs(r.windowOpacity()*100-opacity)>.5:
                    raise ValueError()
            except (ValueError,RuntimeError,OSError):
                try:
                    r.set_extent(self.current[0])
                    r.setWindowOpacity(self.current[1]/100)
                except (ValueError,RuntimeError,OSError):
                    return "unknown"
                return "failed"
        self.current=extent,opacity
        self.rev+=1
        return "ok"


class AppearancePage(QWidget):
    def __init__(self,host):
        super().__init__()
        self.host=host
        self.settings=host.appearance
        layout=QVBoxLayout(self)
        self.status=QLabel()
        layout.addWidget(self.status)
        form=QFormLayout()
        self.extent=QSpinBox()
        self.extent.setRange(10,1000)
        self.extent.setSuffix(" px")
        self.opacity=QSpinBox()
        self.opacity.setRange(1,100)
        self.opacity.setSuffix(" %")
        form.addRow("显示尺寸",self.extent)
        form.addRow("不透明度",self.opacity)
        layout.addLayout(form)
        actions=QHBoxLayout()
        self.save=QPushButton("应用到模拟会话")
        self.save.clicked.connect(self.commit)
        undo=QPushButton("重新读取")
        undo.clicked.connect(self.load)
        actions.addWidget(self.save)
        actions.addWidget(undo)
        layout.addLayout(actions)
        layout.addWidget(QLabel("皮肤预设"))
        self.skins=QComboBox()
        self.skins.setPlaceholderText("等待已验证的皮肤目录")
        self.skins.setEnabled(False)
        layout.addWidget(self.skins)
        self.skin_status=QLabel()
        layout.addWidget(self.skin_status)
        self.skins.activated.connect(self.select_skin)
        layout.addWidget(QLabel("完整角色预设 · 离线会话"))
        self.characters=QComboBox()
        self.characters.setPlaceholderText("等待已验证的角色目录")
        self.characters.activated.connect(self.select_character)
        layout.addWidget(self.characters)
        self.character_status=QLabel()
        self.character_status.setWordWrap(True)
        layout.addWidget(self.character_status)
        layout.addStretch()
        self.load()
        for field in (self.extent,self.opacity):
            field.valueChanged.connect(self.edited)

    def read_characters(self):
        self.characters.clear()
        self.characters.setEnabled(False)
        self.character_token=self.host.character
        self.character_status.clear()
        manager=self.host.presets
        if manager is None:
            return
        if not self.host._current_role():
            self.character_status.setText("角色状态待恢复，QQ 授权已暂停")
            return
        for key in manager.list_presets():
            try:
                doc=manager.validate(key)
            except (RuntimeError,OSError,ValueError):
                continue
            self.characters.addItem(doc["name"],key)
        self.characters.setCurrentIndex(self.characters.findData(self.host.role))
        self.characters.setEnabled(self.characters.count()>1)
        self.character_status.setText("切换角色将解除 QQ 绑定，取消旧回复和语音通知")

    def select_character(self,index):
        if not 0<=index<self.characters.count():
            self.read_characters()
            return
        result=self.host.switch_preset(self.characters.itemData(index),self.character_token)
        self.read_characters()
        self.character_status.setText({
            "ok":"已切换角色，请重新绑定 QQ",
            "unchanged":"当前角色未变化",
            "stale":"角色已变化，请重新确认",
            "invalid":"预设校验未通过，未切换",
            "rollback":"已恢复原角色，请重新绑定 QQ",
            "fault":"角色状态待恢复，QQ 授权已暂停",
        }[result])

    def read_skins(self):
        self.skins.clear()
        self.skins.setEnabled(False)
        self.bound=self.settings.switch
        self.skin_rev=None
        self.skin_status.clear()
        if self.bound is None:
            return
        sw=self.bound
        try:
            record=sw.store.read()
            if sw.fault or sw.catalog.resolve(record["settings"]["gif"])!=sw.active:
                raise ValueError()
            self.skin_rev=record["revision"]
            for sid,entry in sw.catalog.entries.items():
                if sid in sw.catalog.cache:
                    self.skins.addItem(entry["name"],sid)
            self.skins.setCurrentIndex(self.skins.findData(sw.active))
            self.skins.setEnabled(self.skins.count()>1)
        except (ValueError,RuntimeError,OSError,KeyError):
            self.skin_status.setText("皮肤状态待核对")

    def select_skin(self,index):
        sw=self.bound
        if sw is None or sw is not self.settings.switch or not 0<=index<self.skins.count():
            self.read_skins()
            return
        sid=self.skins.itemData(index)
        status=sw.select(sid,self.skin_rev)
        self.read_skins()
        if self.skin_rev is not None:
            self.skin_status.setText({"ok":"已切换外观","conflict":"选择已变化，请重新确认",
                "rolled_back":"未保存，已恢复原皮肤"}.get(status,"未能切换，请核对皮肤"))

    def edited(self):
        self.save.setEnabled(self.dirty() and self.rev==self.settings.rev)

    def dirty(self):
        return self.base!=(self.extent.value(),self.opacity.value())

    def load(self):
        self.read_characters()
        self.read_skins()
        self.rev=self.settings.rev
        self.base=self.settings.current
        self.extent.setValue(self.base[0])
        self.opacity.setValue(self.base[1])
        self.status.setText("外观 · 隔离会话" if self.settings.renderer else "外观 · 离线草稿")
        self.edited()

    def commit(self):
        result=self.settings.apply(self.rev,self.extent.value(),self.opacity.value())
        if result=="ok":
            self.load()
            return True
        self.status.setText({"stale":"外观已变化，请重新读取","invalid":"参数无效",
            "failed":"应用失败，已回滚","unknown":"恢复失败，请核对桌宠状态"}[result])
        return False

    def leave(self):
        if not self.dirty():
            self.load()
            return True
        b=QMessageBox.StandardButton
        result=QMessageBox.question(self,"外观","保存外观草稿？",b.Save|b.Discard|b.Cancel,b.Cancel)
        if result==b.Discard:
            self.load()
            return True
        return result==b.Save and self.commit()
