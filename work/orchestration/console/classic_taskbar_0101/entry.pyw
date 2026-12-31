"""Classic console + API runtime, isolated from the offline build."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[2]
sys.path[:0]=list(map(str,(HERE,HERE.parent,WORK,WORK/'shell/src')))
if __name__=='__main__':
    try:
        from classic_app import run
        run(start_pet=sys.argv[1:] == ["--start-pet"], open_qq=sys.argv[1:] == ["--qq-settings"])
    except Exception as exc:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,'控制台启动失败，请检查本机资源和配置。\n'+type(exc).__name__,'芙宁娜控制台',16)
