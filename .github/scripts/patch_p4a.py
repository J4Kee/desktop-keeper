"""给 python-for-android 的 build.py 打补丁（打包前由 workflow 调用）。

要解决的问题：
p4a 在安装纯 Python 依赖（build.py 里 run_pymodules_install 的最后一步 pip install）时，
pip 命令只写了 `--target ... --no-deps -r requirements.txt`，没带
`--platform / --python-version / --only-binary`。
结果 pip 拿“电脑本机”的平台去检查 requirements.txt 里的安卓 wheel
（例如 charset_normalizer-3.5.3-cp314-cp314-android_24_arm64_v8a.whl），
报 `not a supported wheel on this platform`，打包失败。

补丁内容：
把那条 pip install 命令补上和 p4a 自己安装预编译 wheel 时相同的参数
（--only-binary=:all: --python-version <目标 python 版本> --platform=android_...）。

用法：python3 patch_p4a.py <p4a 目录>/pythonforandroid/build.py
"""
import io
import sys


def main():
    path = sys.argv[1]
    with io.open(path, encoding="utf-8") as f:
        lines = f.read().splitlines(keepends=True)

    out = []
    patched = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        if '--no-deps -r requirements.txt"' in line:
            indent = line[: len(line) - len(line.lstrip())]
            out.append(indent + '"install -v --target \'{0}\' --no-deps --only-binary=:all: "\n')
            out.append(indent + '"--python-version {1} " +\n')
            out.append(indent + '" ".join("--platform=" + t for t in\n')
            out.append(indent + '                         PyProjectRecipe.get_wheel_platform_tags(arch.arch, ctx)) +\n')
            out.append(indent + '" -r requirements.txt"\n')
            # 下一行是 ).format(...)，给它补上第二个参数（目标 python 版本）
            nxt = lines[i + 1]
            if ".format(ctx.get_site_packages_dir(arch).replace(" not in nxt:
                raise SystemExit("patch: unexpected next line: %r" % nxt)
            stripped = nxt.rstrip()
            if not stripped.endswith("),"):
                raise SystemExit("patch: unexpected format line: %r" % nxt)
            out.append(stripped[:-2] + ', Recipe.get_recipe("python3", ctx).version),\n')
            patched += 1
            i += 2
            continue
        out.append(line)
        i += 1

    if patched != 1:
        raise SystemExit("patch: expected to patch 1 place, found %d" % patched)

    with io.open(path, "w", encoding="utf-8", newline="") as f:
        f.write("".join(out))
    print("patch_p4a: patched %s" % path)


if __name__ == "__main__":
    main()
