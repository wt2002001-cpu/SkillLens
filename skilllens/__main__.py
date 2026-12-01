import argparse
import webbrowser

from .config import Configuration
from .server import SkillServer


def main():
    parser = argparse.ArgumentParser(description="SkillLens · Agent Skills 上下文体检仪")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认仅本机）")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--roots", nargs="+", default=[], metavar="PATH", help="添加扫描目录")
    parser.add_argument("--only-custom-roots", action="store_true", help="仅扫描本次显式传入的目录")
    parser.add_argument("--no-browser", action="store_true", help="跳过自动打开浏览器")
    args = parser.parse_args()
    try:
        config = Configuration(args.roots, args.only_custom_roots)
        with SkillServer((args.host, args.port), config) as server:
            url = f"http://{args.host}:{server.server_port}"
            print(f"SkillLens running at {url}", flush=True)
            print("扫描目录：" + ("、".join(r["path"] for r in config.roots if r["enabled"]) or "无"), flush=True)
            if not args.no_browser:
                webbrowser.open(url)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nSkillLens 已关闭。")
    except (ValueError, OSError, OverflowError) as exc:
        parser.exit(1, f"启动失败：{exc}\n")


if __name__ == "__main__":
    main()
