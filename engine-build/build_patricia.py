#!/usr/bin/env python3
"""Compile the REAL Patricia engine (https://github.com/Adam-Kulju/Patricia) to WebAssembly.

Patricia's source is used as-is. Only the following mechanical changes are applied
(single-threaded WASM, no filesystem):
  * NNUE nets are loaded at runtime from nets.bin instead of INCBIN
  * std::thread / barriers removed (search runs synchronously inside `go`)
  * stdin loop turned into a per-command function (uci_line)
  * Syzygy tablebase probing stubbed out (no files in a browser)
Usage: python3 build_patricia.py [--src PATH_TO_PATRICIA_REPO] [--out DIR]
"""
import argparse, os, re, shutil, subprocess, sys

PIN = "8a19bab"  # Patricia commit used for the shipped build

ap = argparse.ArgumentParser()
ap.add_argument("--src", default=None)
ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "assets", "patricia"))
a = ap.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
work = os.path.join(here, "_work")
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)

src = a.src
if not src:
    src = os.path.join(work, "Patricia")
    subprocess.check_call(["git", "clone", "https://github.com/Adam-Kulju/Patricia.git", src])
    subprocess.check_call(["git", "-C", src, "checkout", PIN])
eng = os.path.join(src, "engine")
dst = os.path.join(work, "src")
shutil.copytree(os.path.join(eng, "src"), dst)

def rd(n):
    return open(os.path.join(dst, n), encoding="utf-8").read().replace("\r\n", "\n")
def wr(n, s):
    open(os.path.join(dst, n), "w", encoding="utf-8", newline="\n").write(s)
def sub(s, old, new, cnt=1):
    assert old in s, "patch target missing: " + old[:70]
    return s.replace(old, new, cnt)

# ---- nnue.h: runtime-loaded nets
s = rd("nnue.h")
s = sub(s, '#define INCBIN_PREFIX g_\n#include "incbin.h"\n#undef INCBIN_ALIGNMENT\n#define INCBIN_ALIGNMENT 64\n', "")
s = sub(s, 'INCBIN(nnue, "nets/fingolfin.nnue");\nINCBIN(nnue2, "nets/finarfin.nnue");\nINCBIN(nnue3, "nets/feanor.nnue");\n',
       "const unsigned char *g_nnueData = nullptr;\nconst unsigned char *g_nnue2Data = nullptr;\nconst unsigned char *g_nnue3Data = nullptr;\n")
wr("nnue.h", s)

# ---- utils.h: no threads
s = rd("utils.h")
s = sub(s, "#include <condition_variable>\n#include <mutex>\n", "#include <atomic>\n")
s = sub(s, "#include <thread>\n", "")
s = sub(s, "std::vector<std::thread> threads;", "std::vector<int> threads;")
i = s.index("class Barrier {"); j = s.index("Barrier reset_barrier{1};")
s = s[:i] + "class Barrier {\npublic:\n  Barrier(int64_t) {}\n  auto reset(int64_t) -> void {}\n  auto arrive_and_wait() {}\n};\n\n" + s[j:]
wr("utils.h", s)

# ---- search.h: no sleeping
s = rd("search.h")
s = sub(s, "      std::this_thread::sleep_for(std::chrono::milliseconds(\n          thread_info.opt_time - time_elapsed(thread_info.start_time)));\n", "")
wr("search.h", s)

# ---- uci.h: synchronous search + per-command function
s = rd("uci.h")
i = s.index("void run_thread("); j = s.index("uint64_t perft(")
s = s[:i] + "void run_thread(Position &position, ThreadInfo &thread_info) {\n  if (thread_info.is_human) {\n    search_human(position, thread_info);\n  } else {\n    search_position(position, thread_info, TT);\n  }\n}\n\n" + s[j:]
k = s.index("void uci(ThreadInfo &thread_info, Position &position) {")
head, body = s[:k], s[k:]
body = sub(body, '''void uci(ThreadInfo &thread_info, Position &position) {
  setvbuf(stdin, NULL, _IONBF, 0);
  setvbuf(stdout, NULL, _IONBF, 0);

  printf("Patricia Chess Engine, written by Adam Kulju\\n\\n\\n");

  new_game(thread_info, TT);
  set_board(position, thread_info,
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");

  std::string input;

  std::thread s;

  while (getline(std::cin, input)) {
''', '''void uci_init(ThreadInfo &thread_info, Position &position) {
  setvbuf(stdout, NULL, _IONBF, 0);
  new_game(thread_info, TT);
  set_board(position, thread_info,
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
}

void uci_line(ThreadInfo &thread_info, Position &position,
              const std::string &input) {
  {
''')
a1 = body.index('    if (command == "quit") {'); a2 = body.index('    else if (command == "uci") {')
body = body[:a1] + '    if (command == "quit") {\n      return;\n    }\n\n' + body[a2:]
body = sub(body, "        continue;\n", "        return;\n")
b1 = body.index('      else if (name == "Threads") {'); b2 = body.index('      else if (name == "Skill_Level") {')
body = body[:b1] + '      else if (name == "Threads") {\n        thread_data.num_threads = 1;\n      }\n\n' + body[b2:]
body = sub(body, '''    else if (command == "stop") {
      thread_data.stop = true;

      if (s.joinable()) {
        s.join();
      }
    }''', '''    else if (command == "stop") {
    }''')
body = sub(body, '''    else if (command == "ucinewgame") {
      thread_data.stop = true;

      if (s.joinable()) {
        s.join();
      }

''', '''    else if (command == "ucinewgame") {
''')
body = sub(body, '''      for (int i = 0; i < thread_data.thread_infos.size(); i++) {
        while (thread_data.thread_infos[i].searching) {
          ;
        }
      }
      if (s.joinable()) {
        s.join();
      }
''', "")
body = sub(body, "run_thread(position, thread_info, s);", "run_thread(position, thread_info);")
wr("uci.h", head + body)

# ---- entry point
entry = r'''#include "search.h"
#include "uci.h"
#include <memory>
#include <stdio.h>
#include <stdlib.h>
#include <string>

// Syzygy is not available in the browser: stubs.
unsigned TB_LARGEST = 0;
bool tb_init_impl(const char *) { return false; }
bool tb_init(const char *) { TB_LARGEST = 0; return false; }
unsigned tb_probe_wdl_impl(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t,
                           uint64_t, uint64_t, uint64_t, unsigned, bool) {
  return TB_RESULT_FAILED;
}

static Position g_position;
static std::unique_ptr<ThreadInfo> g_ti;
static unsigned char *g_nets = nullptr;
static char g_buf[16384];

extern "C" {
__attribute__((export_name("pat_nets_alloc"))) unsigned char *pat_nets_alloc(unsigned n) {
  g_nets = (unsigned char *)aligned_alloc(64, ((size_t)n + 63) / 64 * 64);
  return g_nets;
}
__attribute__((export_name("pat_nets_set"))) void pat_nets_set(unsigned stride) {
  g_nnueData = g_nets;
  g_nnue2Data = g_nets + stride;
  g_nnue3Data = g_nets + 2 * (size_t)stride;
}
__attribute__((export_name("pat_init"))) void pat_init() {
  g_ti = std::make_unique<ThreadInfo>();
  init_LMR();
  init_bbs();
  uci_init(*g_ti, g_position);
}
__attribute__((export_name("pat_buf"))) char *pat_buf() { return g_buf; }
__attribute__((export_name("pat_cmd"))) void pat_cmd() {
  uci_line(*g_ti, g_position, std::string(g_buf));
  fflush(stdout);
}
}
'''
wr("entry.cpp", entry)

# ---- compile
os.makedirs(a.out, exist_ok=True)
zig = [sys.executable, "-m", "ziglang", "c++"]
common = ["-target", "wasm32-wasi", "-O3", "-std=c++20", "-ffast-math", "-fno-exceptions", "-DNDEBUG",
          "-mexec-model=reactor", "-I", dst, os.path.join(dst, "entry.cpp"),
          "-Wl,--max-memory=1610612736", "-Wl,-z,stack-size=1048576"]
for name, extra in (("patricia.wasm", []), ("patricia-simd.wasm", ["-msimd128"])):
    cmd = zig + common + extra + ["-o", os.path.join(a.out, name)]
    print(" ".join(cmd)); subprocess.check_call(cmd)

# ---- nets.bin (3 nets, 64-byte aligned stride)
names = ["fingolfin", "finarfin", "feanor"]
raw = [open(os.path.join(eng, "nets", n + ".nnue"), "rb").read() for n in names]
size = len(raw[0]); assert all(len(r) == size for r in raw)
stride = (size + 63) // 64 * 64
with open(os.path.join(a.out, "nets.bin"), "wb") as f:
    for r in raw:
        f.write(r + b"\0" * (stride - len(r)))
open(os.path.join(a.out, "nets.json"), "w").write('{"stride":%d,"count":3}' % stride)
print("OK", stride)
