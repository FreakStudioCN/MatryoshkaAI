import argparse
from pathlib import Path
import subprocess
import sys
from elftools.elf.elffile import ELFFile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--micropython", type=Path, required=True)
    parser.add_argument("--cc", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.build.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).with_name("jpeg_encoder.c")
    header = args.build / "jpeg_encoder.config.h"
    linker = args.micropython / "tools/mpy_ld.py"
    subprocess.run([
        sys.executable, str(linker), "--arch", "xtensawin", "--preprocess",
        "-o", str(header), str(source),
    ], check=True)
    flags = ["-Os", "-fpic", "-fno-common", "-fno-builtin", "-DNDEBUG"]
    objects = []
    for index, path in enumerate((source, source.with_name("jpge.cpp"))):
        output = args.build / (str(index) + ".o")
        if path.suffix == ".c":
            command = [str(args.cc)] + flags + [
                "-std=c99", "-I" + str(args.micropython), "-DNO_QSTR",
                "-DMICROPY_ENABLE_DYNRUNTIME", "-DMICROPY_FLOAT_IMPL=MICROPY_FLOAT_IMPL_FLOAT",
                '-DMP_CONFIGFILE="' + header.as_posix() + '"',
            ]
        else:
            command = [str(args.cc).replace("gcc.exe", "g++.exe")] + flags + [
                "-std=c++11", "-fno-exceptions", "-fno-rtti", "-fno-threadsafe-statics",
                "-fno-weak",
            ]
        subprocess.run(command + ["-c", str(path), "-o", str(output)], check=True)
        with output.open("rb") as file:
            sections = [section.name for section in ELFFile(file).iter_sections()]
        rename = []
        for name in sections:
            if name.startswith((".text", ".rodata", ".data.rel.ro", ".bss")):
                rename += ["--rename-section", name + "=" + name + ".unit" + str(index)]
        subprocess.run([
            str(args.cc).replace("gcc.exe", "objcopy.exe"),
        ] + rename + [str(output)], check=True)
        objects.append(output)
    libgcc = subprocess.check_output([
        str(args.cc), "--print-libgcc-file-name",
    ], text=True).strip()
    subprocess.run([
        sys.executable, str(linker), "--arch", "xtensawin", "--qstrs", str(header),
        "-l", libgcc, "-o", str(args.output),
    ] + [str(path) for path in objects], check=True)
    print("Built {} ({} bytes)".format(args.output, args.output.stat().st_size))


if __name__ == "__main__":
    main()
