import argparse
import concurrent.futures
from pathlib import Path
import re
import subprocess
import sys
from elftools.elf.elffile import ELFFile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--micropython", type=Path, required=True)
    parser.add_argument("--opus", type=Path, required=True)
    parser.add_argument("--cc", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.build.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).with_name("opus_decoder.c")
    header = args.build / "opus_decoder.config.h"
    linker = args.micropython / "tools/mpy_ld.py"
    subprocess.run([
        sys.executable, str(linker), "--arch", "xtensawin", "--preprocess",
        "-o", str(header), str(source),
    ], check=True)
    flags = [
        "-std=c99", "-Os", "-fpic", "-fno-common", "-fno-builtin",
        "-DNDEBUG", "-DOPUS_BUILD",
        "-DFIXED_POINT", "-DDISABLE_FLOAT_API", "-DNONTHREADSAFE_PSEUDOSTACK",
        '-DPACKAGE_VERSION="1.5.2"',
        "-I" + str(args.opus / "include"), "-I" + str(args.opus),
        "-I" + str(args.opus / "celt"), "-I" + str(args.opus / "silk"),
        "-I" + str(args.opus / "silk/fixed"),
    ]
    sources = []
    for name, groups in (
        ("opus_sources.mk", ("OPUS_SOURCES",)),
        ("celt_sources.mk", ("CELT_SOURCES",)),
        ("silk_sources.mk", ("SILK_SOURCES", "SILK_SOURCES_FIXED")),
    ):
        text = (args.opus / name).read_text().replace("\\\n", " ")
        for group in groups:
            match = re.search(r"^" + group + r"\s*=([^\n]*)", text, re.MULTILINE)
            sources.extend(args.opus / item for item in match.group(1).split())
    sources.append(source)

    def compile_source(item):
        index, path = item
        output = args.build / (str(index) + ".o")
        command = [str(args.cc)] + flags
        if path == source:
            command += [
                "-I" + str(args.micropython), "-DNO_QSTR",
                "-DMICROPY_ENABLE_DYNRUNTIME", "-DMICROPY_FLOAT_IMPL=MICROPY_FLOAT_IMPL_FLOAT",
                '-DMP_CONFIGFILE="' + header.as_posix() + '"',
            ]
        subprocess.run(command + ["-c", str(path), "-o", str(output)], check=True)
        with output.open("rb") as file:
            sections = [section.name for section in ELFFile(file).iter_sections()]
        rename = []
        for name in sections:
            if name.startswith((".text", ".rodata", ".data.rel.ro", ".bss")):
                rename += ["--rename-section", name + "=" + name + ".unit" + str(index)]
        objcopy = str(args.cc).replace("gcc.exe", "objcopy.exe")
        subprocess.run([objcopy] + rename + [str(output)], check=True)
        return output

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        objects = list(pool.map(compile_source, enumerate(sources)))
    archive = args.build / "libopus.a"
    ar = str(args.cc).replace("gcc.exe", "ar.exe")
    subprocess.run([
        ar, "rcs", str(archive),
    ] + [str(path) for path in objects[:-1]], check=True)
    libgcc = subprocess.check_output([
        str(args.cc), "--print-libgcc-file-name"
    ], text=True).strip()
    subprocess.run([
        sys.executable, str(linker), "--arch", "xtensawin", "--qstrs", str(header),
        "-l", str(archive), "-l", libgcc,
        "-o", str(args.output), str(objects[-1]),
    ], check=True)
    print("Built {} ({} bytes)".format(args.output, args.output.stat().st_size))


if __name__ == "__main__":
    main()
