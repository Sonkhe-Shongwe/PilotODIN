"""Stage and inspect exactly the owner-approved Ubuntu-24.04 native packages.
No sudo, installation, package execution, system APT writes or retries.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import pwd
import re
import resource
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time

OP = "P4-WSL-V21-NATIVE-RECOVERY-20261201"
PREVIOUS_OP = "P4-WSL-V2-NATIVE-ARCHIVES-20261201-R1"
STAGE = "START"
PACKAGE = None
ROWS = [
  {
    "architecture": "amd64",
    "bytes": 3264258,
    "filename": "pool/main/g/glibc/libc6_2.39-0ubuntu8.12_amd64.deb",
    "installed_bytes": 13755392,
    "package": "libc6",
    "previous": "2.39-0ubuntu8.8",
    "sha256": "d821b41fc59cb4978ecd53bc83e5c964ac15d305c8d2ac4c8a35aebe55010fb9",
    "version": "2.39-0ubuntu8.12"
  },
  {
    "architecture": "amd64",
    "bytes": 681714,
    "filename": "pool/main/g/glibc/libc-bin_2.39-0ubuntu8.12_amd64.deb",
    "installed_bytes": 2237440,
    "package": "libc-bin",
    "previous": "2.39-0ubuntu8.8",
    "sha256": "22f0393621e72ed1b53d228ee332180269182b5445761c7d7b74f5cba75a1dd6",
    "version": "2.39-0ubuntu8.12"
  },
  {
    "architecture": "all",
    "bytes": 681370,
    "filename": "pool/universe/a/autoconf-archive/autoconf-archive_20220903-3_all.deb",
    "installed_bytes": 6107136,
    "package": "autoconf-archive",
    "previous": None,
    "sha256": "36b178ef82b4a7fe8c4b7c4992b569b6f61454f2d1ec7b17f28d2570174a95b7",
    "version": "20220903-3"
  },
  {
    "architecture": "amd64",
    "bytes": 243640,
    "filename": "pool/main/m/m4/m4_1.4.19-4build1_amd64.deb",
    "installed_bytes": 638976,
    "package": "m4",
    "previous": None,
    "sha256": "30ea715845a1863abd55d11e47ab91513130bf347852d4cdeae69e9d98fa795c",
    "version": "1.4.19-4build1"
  },
  {
    "architecture": "amd64",
    "bytes": 300754,
    "filename": "pool/main/f/flex/flex_2.6.4-8.2build1_amd64.deb",
    "installed_bytes": 954368,
    "package": "flex",
    "previous": None,
    "sha256": "c5604f55827b50e3f568b4731b7799f86b147454c867be02bc141d9d8ce561ff",
    "version": "2.6.4-8.2build1"
  },
  {
    "architecture": "all",
    "bytes": 4231592,
    "filename": "pool/main/g/glibc/locales_2.39-0ubuntu8.12_all.deb",
    "installed_bytes": 17117184,
    "package": "locales",
    "previous": "2.39-0ubuntu8.8",
    "sha256": "0047f997c3799818514d1d08fece7cf2614a61e5505678bcf0c9558587a85d1d",
    "version": "2.39-0ubuntu8.12"
  },
  {
    "architecture": "amd64",
    "bytes": 97288,
    "filename": "pool/main/libu/libuv1/libuv1t64_1.48.0-1.1build1_amd64.deb",
    "installed_bytes": 270336,
    "package": "libuv1t64",
    "previous": None,
    "sha256": "72a1856b30af1e533494ab90742a2446f4491b15ddebcade6661a6e8d61b4359",
    "version": "1.48.0-1.1build1"
  },
  {
    "architecture": "all",
    "bytes": 338946,
    "filename": "pool/main/a/autoconf/autoconf_2.71-3_all.deb",
    "installed_bytes": 2072576,
    "package": "autoconf",
    "previous": None,
    "sha256": "cc3f9f7a1e576173fb59c36652c0a67c6426feae752b352404ba92dfcb1b26c9",
    "version": "2.71-3"
  },
  {
    "architecture": "all",
    "bytes": 44886,
    "filename": "pool/main/a/autotools-dev/autotools-dev_20220109.1_all.deb",
    "installed_bytes": 137216,
    "package": "autotools-dev",
    "previous": None,
    "sha256": "d909f0327b09d9a9136239caca975df89782fa28efd721c4eb4caea422d3fc5a",
    "version": "20220109.1"
  },
  {
    "architecture": "all",
    "bytes": 558172,
    "filename": "pool/main/a/automake-1.16/automake_1.16.5-1.3ubuntu1_all.deb",
    "installed_bytes": 1613824,
    "package": "automake",
    "previous": None,
    "sha256": "5ae9a98e73545002cd891f028859941af2a3c760cb6190e635c7ef36953912de",
    "version": "1:1.16.5-1.3ubuntu1"
  },
  {
    "architecture": "amd64",
    "bytes": 748794,
    "filename": "pool/main/b/bison/bison_3.8.2+dfsg-1ubuntu0.24.04.1_amd64.deb",
    "installed_bytes": 2514944,
    "package": "bison",
    "previous": None,
    "sha256": "9d75084d1293f68f3c1a2ee677dea5baa4e010bac2d4c455d8e23177e97aa353",
    "version": "2:3.8.2+dfsg-1ubuntu0.24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 383406,
    "filename": "pool/main/liba/libarchive/libarchive13t64_3.7.2-2ubuntu0.9_amd64.deb",
    "installed_bytes": 926720,
    "package": "libarchive13t64",
    "previous": None,
    "sha256": "b4e618d2237da9b00b88947113ebad8f93134f07f670a2df59cc5201c6c4307f",
    "version": "3.7.2-2ubuntu0.9"
  },
  {
    "architecture": "amd64",
    "bytes": 82754,
    "filename": "pool/main/libj/libjsoncpp/libjsoncpp25_1.9.5-6build1_amd64.deb",
    "installed_bytes": 242688,
    "package": "libjsoncpp25",
    "previous": None,
    "sha256": "8efea5b75952f3ad1c40e6b5b31de687c297ea29f87f8b63efebb55e13467211",
    "version": "1.9.5-6build1"
  },
  {
    "architecture": "amd64",
    "bytes": 128748,
    "filename": "pool/main/r/rhash/librhash0_1.4.3-3build1_amd64.deb",
    "installed_bytes": 235520,
    "package": "librhash0",
    "previous": None,
    "sha256": "e9ee69963ff1a56378b9c5ffdd21ea0feaec9647c522349b7612b25103490528",
    "version": "1.4.3-3build1"
  },
  {
    "architecture": "all",
    "bytes": 2154936,
    "filename": "pool/main/c/cmake/cmake-data_3.28.3-1build7_all.deb",
    "installed_bytes": 11247616,
    "package": "cmake-data",
    "previous": None,
    "sha256": "20a3b644211ce82f35c24f1f5052199adeb0ac159978a8740fd6c0959611557f",
    "version": "3.28.3-1build7"
  },
  {
    "architecture": "amd64",
    "bytes": 11190006,
    "filename": "pool/main/c/cmake/cmake_3.28.3-1build7_amd64.deb",
    "installed_bytes": 37368832,
    "package": "cmake",
    "previous": None,
    "sha256": "4b0a7f8c0daf27b26b46997d994ae5d1ee7a3d11dfcda9f7627bb1462c162295",
    "version": "3.28.3-1build7"
  },
  {
    "architecture": "amd64",
    "bytes": 51616,
    "filename": "pool/main/g/gcc-13/gcc-13-base_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 115712,
    "package": "gcc-13-base",
    "previous": None,
    "sha256": "e859aca26585bb91113a451f1e66bc0e5283cb08797d679aacc1d936ae6dff8e",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 679812,
    "filename": "pool/main/i/isl/libisl23_0.26-3build1.1_amd64.deb",
    "installed_bytes": 2080768,
    "package": "libisl23",
    "previous": None,
    "sha256": "4e040926e50fb961fae9bf95660189d468336a4a17bc321872c434fc8f777e7f",
    "version": "0.26-3build1.1"
  },
  {
    "architecture": "amd64",
    "bytes": 54636,
    "filename": "pool/main/m/mpclib3/libmpc3_1.3.1-1build1.1_amd64.deb",
    "installed_bytes": 152576,
    "package": "libmpc3",
    "previous": None,
    "sha256": "cebe6098bb3d66fdacac9dc6fe406a651216d9c00f27c3f9c159d15d96cdf864",
    "version": "1.3.1-1build1.1"
  },
  {
    "architecture": "amd64",
    "bytes": 10714542,
    "filename": "pool/main/g/gcc-13/cpp-13-x86-64-linux-gnu_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 31546368,
    "package": "cpp-13-x86-64-linux-gnu",
    "previous": None,
    "sha256": "2ca48bf0c2d6465bc39322899715a85d934b4d7442dd5586a7bebbe3ce0f806b",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 1042,
    "filename": "pool/main/g/gcc-13/cpp-13_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 11264,
    "package": "cpp-13",
    "previous": None,
    "sha256": "c7535331fbb183c802c3bf4b6b210872dcc12d0421b3212b3c4b940f2c59ed3a",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 5326,
    "filename": "pool/main/g/gcc-defaults/cpp-x86-64-linux-gnu_13.2.0-7ubuntu1_amd64.deb",
    "installed_bytes": 20480,
    "package": "cpp-x86-64-linux-gnu",
    "previous": None,
    "sha256": "85059b30960de3582e8612740614da3dfe47241d0368a28dea686188cf7648dd",
    "version": "4:13.2.0-7ubuntu1"
  },
  {
    "architecture": "amd64",
    "bytes": 22442,
    "filename": "pool/main/g/gcc-defaults/cpp_13.2.0-7ubuntu1_amd64.deb",
    "installed_bytes": 37888,
    "package": "cpp",
    "previous": None,
    "sha256": "b51f8094760f7b41afdcb1fe1b5a57fc64b75a090859918af17450a10f8c7d31",
    "version": "4:13.2.0-7ubuntu1"
  },
  {
    "architecture": "amd64",
    "bytes": 48002,
    "filename": "pool/main/g/gcc-14/libcc1-0_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 151552,
    "package": "libcc1-0",
    "previous": None,
    "sha256": "454456436ca767817a860557263d7cc2489f0a410f03efff4c0bb236d579ec09",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 148062,
    "filename": "pool/main/g/gcc-14/libgomp1_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 381952,
    "package": "libgomp1",
    "previous": None,
    "sha256": "e8a95ec58125b4933597f30ff56c2ae10edf90f287262e366d4b6edea3019144",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 29702,
    "filename": "pool/main/g/gcc-14/libitm1_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 117760,
    "package": "libitm1",
    "previous": None,
    "sha256": "1fca498129dd3510294809d77ee754f72a9de281111200e9b7b9a5adf37faa9f",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 10466,
    "filename": "pool/main/g/gcc-14/libatomic1_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 50176,
    "package": "libatomic1",
    "previous": None,
    "sha256": "fe49cbbc7be753528380c724a8eef5f1e31dffa9221f692c5069048d81c7449d",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 3026656,
    "filename": "pool/main/g/gcc-14/libasan8_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 11049984,
    "package": "libasan8",
    "previous": None,
    "sha256": "8321aac6230fa1da320e76eb6288b7436164624aec449ed3933ea6c4cc86daac",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 1321652,
    "filename": "pool/main/g/gcc-14/liblsan0_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 3919872,
    "package": "liblsan0",
    "previous": None,
    "sha256": "dc0c2a1a053e833ba4d71e1ec2ba4244fe301761ad4a91d6725f927a52d86a14",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 2771910,
    "filename": "pool/main/g/gcc-14/libtsan2_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 9115648,
    "package": "libtsan2",
    "previous": None,
    "sha256": "8cbcc9b3ae5ef23b449383d47a9035b27596e307d7dce7df9b83d47a7acd1d91",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 1183812,
    "filename": "pool/main/g/gcc-14/libubsan1_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 3444736,
    "package": "libubsan1",
    "previous": None,
    "sha256": "a16dea3abe2dcac99bcfae27e7e5672fde64573c3c170dcb0cd55631238f9814",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 1640706,
    "filename": "pool/main/g/gcc-14/libhwasan0_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 5014528,
    "package": "libhwasan0",
    "previous": None,
    "sha256": "2195318cfe68fe16b601913ef7b33c9a900372f57861643fdc9ae6fef84534cd",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 153316,
    "filename": "pool/main/g/gcc-14/libquadmath0_14.2.0-4ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 307200,
    "package": "libquadmath0",
    "previous": None,
    "sha256": "dc8f0ca542e09d662f29370c8393c016440dd4bc5c996c5fcc19f632b63ce3b0",
    "version": "14.2.0-4ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 2680642,
    "filename": "pool/main/g/gcc-13/libgcc-13-dev_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 16467968,
    "package": "libgcc-13-dev",
    "previous": None,
    "sha256": "cd689db2691edaa10f37329307292796bb599e722e0505c79e14caaa1fe9a93a",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 21084546,
    "filename": "pool/main/g/gcc-13/gcc-13-x86-64-linux-gnu_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 62804992,
    "package": "gcc-13-x86-64-linux-gnu",
    "previous": None,
    "sha256": "a134b0319a82d14581b3a14820d2832af4ec9778ed8b9b4ddaeecfb0555ec325",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 494262,
    "filename": "pool/main/g/gcc-13/gcc-13_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 566272,
    "package": "gcc-13",
    "previous": None,
    "sha256": "7438ff160b020a74970672189ecae25d0ca650de6d7f543f12a3134192cffbd9",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 1212,
    "filename": "pool/main/g/gcc-defaults/gcc-x86-64-linux-gnu_13.2.0-7ubuntu1_amd64.deb",
    "installed_bytes": 25600,
    "package": "gcc-x86-64-linux-gnu",
    "previous": None,
    "sha256": "72e79089a10e381360bfc6f03c5e5d8c2ff177d6dbac2cd7ffb3cc1383f57591",
    "version": "4:13.2.0-7ubuntu1"
  },
  {
    "architecture": "amd64",
    "bytes": 5018,
    "filename": "pool/main/g/gcc-defaults/gcc_13.2.0-7ubuntu1_amd64.deb",
    "installed_bytes": 37888,
    "package": "gcc",
    "previous": None,
    "sha256": "0e0bb8b25153ed1c44ab92bc219eed469fcb5820c5c0bc6454b2fd366a33d3ee",
    "version": "4:13.2.0-7ubuntu1"
  },
  {
    "architecture": "amd64",
    "bytes": 20450,
    "filename": "pool/main/g/glibc/libc-dev-bin_2.39-0ubuntu8.12_amd64.deb",
    "installed_bytes": 110592,
    "package": "libc-dev-bin",
    "previous": None,
    "sha256": "74ac21dab2a0a6524a2cf9de623adf1bb1f7d9b672e6b0f70adec0c40452bae3",
    "version": "2.39-0ubuntu8.12"
  },
  {
    "architecture": "amd64",
    "bytes": 1711930,
    "filename": "pool/main/l/linux/linux-libc-dev_6.8.0-151.151_amd64.deb",
    "installed_bytes": 7997440,
    "package": "linux-libc-dev",
    "previous": None,
    "sha256": "badd744a9dc7e43c53975ac08d88e23dd13223f2334637c25fd9b9e9bb5d236d",
    "version": "6.8.0-151.151"
  },
  {
    "architecture": "amd64",
    "bytes": 111780,
    "filename": "pool/main/libx/libxcrypt/libcrypt-dev_4.4.36-4build1_amd64.deb",
    "installed_bytes": 352256,
    "package": "libcrypt-dev",
    "previous": None,
    "sha256": "2edff420ef80b4a3f3751e65c33423ef30e563122a58b759e4854ea8d84ba1b1",
    "version": "1:4.4.36-4build1"
  },
  {
    "architecture": "amd64",
    "bytes": 67446,
    "filename": "pool/main/r/rpcsvc-proto/rpcsvc-proto_1.4.2-0ubuntu7_amd64.deb",
    "installed_bytes": 250880,
    "package": "rpcsvc-proto",
    "previous": None,
    "sha256": "7eb710fe148d224c159ddec1ceb0ba53ead52a80a6793dcdae1474acf20d8f71",
    "version": "1.4.2-0ubuntu7"
  },
  {
    "architecture": "amd64",
    "bytes": 2124506,
    "filename": "pool/main/g/glibc/libc6-dev_2.39-0ubuntu8.12_amd64.deb",
    "installed_bytes": 13427712,
    "package": "libc6-dev",
    "previous": None,
    "sha256": "d81dd6dc9d515762cc93f338efa6219252acf3e2e87b5b89dd7dc517741e6eed",
    "version": "2.39-0ubuntu8.12"
  },
  {
    "architecture": "amd64",
    "bytes": 2419834,
    "filename": "pool/main/g/gcc-13/libstdc++-13-dev_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 22181888,
    "package": "libstdc++-13-dev",
    "previous": None,
    "sha256": "ee5633e863e19c3381ed97842ce35ed32ede96a3d1ae4e94c051d3036fe21347",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 12161938,
    "filename": "pool/main/g/gcc-13/g++-13-x86-64-linux-gnu_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 34350080,
    "package": "g++-13-x86-64-linux-gnu",
    "previous": None,
    "sha256": "0bd6af6164252d4ea9170d201ee4c10a3120fe0fc04985a00be3bc9076353844",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 16048,
    "filename": "pool/main/g/gcc-13/g++-13_13.3.0-6ubuntu2~24.04.1_amd64.deb",
    "installed_bytes": 29696,
    "package": "g++-13",
    "previous": None,
    "sha256": "0f3ef964b8a91a9cd7bebfd126839a21941c55547cadcf4aa00204bc8cc43985",
    "version": "13.3.0-6ubuntu2~24.04.1"
  },
  {
    "architecture": "amd64",
    "bytes": 964,
    "filename": "pool/main/g/gcc-defaults/g++-x86-64-linux-gnu_13.2.0-7ubuntu1_amd64.deb",
    "installed_bytes": 11264,
    "package": "g++-x86-64-linux-gnu",
    "previous": None,
    "sha256": "145b027a542db5b21f85d4f9e242f51c62c69914fc484adb3a4881ca8e2f3913",
    "version": "4:13.2.0-7ubuntu1"
  },
  {
    "architecture": "amd64",
    "bytes": 1100,
    "filename": "pool/main/g/gcc-defaults/g++_13.2.0-7ubuntu1_amd64.deb",
    "installed_bytes": 13312,
    "package": "g++",
    "previous": None,
    "sha256": "800a84b369c64b18d65f0fb5c1533de0446c880ee4f1cadad64e3363327f63f0",
    "version": "4:13.2.0-7ubuntu1"
  },
  {
    "architecture": "amd64",
    "bytes": 103172,
    "filename": "pool/universe/g/gperf/gperf_3.1-1build1_amd64.deb",
    "installed_bytes": 270336,
    "package": "gperf",
    "previous": None,
    "sha256": "f6701027304592fe819d219a5ee00d8b56ba4b2a05a7623dd923f1884d595042",
    "version": "3.1-1build1"
  },
  {
    "architecture": "amd64",
    "bytes": 30652,
    "filename": "pool/main/p/pkgconf/libpkgconf3_1.8.1-2build1_amd64.deb",
    "installed_bytes": 103424,
    "package": "libpkgconf3",
    "previous": None,
    "sha256": "fc3a57e8f931ec06cb7c51acc56878f1fec247ff02a7adcab26905c2faeb2792",
    "version": "1.8.1-2build1"
  },
  {
    "architecture": "all",
    "bytes": 166404,
    "filename": "pool/main/libt/libtool/libtool_2.4.7-7build1_all.deb",
    "installed_bytes": 1242112,
    "package": "libtool",
    "previous": None,
    "sha256": "9d1d707179675d38e024bb13613b1d99e0d33fa6c45e5f3bcba19340781781d3",
    "version": "2.4.7-7build1"
  },
  {
    "architecture": "amd64",
    "bytes": 84062,
    "filename": "pool/main/libt/libtool/libtool-bin_2.4.7-7build1_amd64.deb",
    "installed_bytes": 398336,
    "package": "libtool-bin",
    "previous": None,
    "sha256": "23959c8be74b4433d635c76e61a6c4bb62f10d3899362598c53173e8e57c0f8a",
    "version": "2.4.7-7build1"
  },
  {
    "architecture": "amd64",
    "bytes": 179752,
    "filename": "pool/main/m/make-dfsg/make_4.3-4.1build2_amd64.deb",
    "installed_bytes": 413696,
    "package": "make",
    "previous": None,
    "sha256": "1fe6a815b56c7b6e9ce4086a363f09444bbd0a0d30e230c453d0b78e44b57a99",
    "version": "4.3-4.1build2"
  },
  {
    "architecture": "amd64",
    "bytes": 458884,
    "filename": "pool/universe/n/nasm/nasm_2.16.01-1build1_amd64.deb",
    "installed_bytes": 3406848,
    "package": "nasm",
    "previous": None,
    "sha256": "22eede0f2dd62343b0298182f62f7485704fe02f166395b02c92a8883377e0b3",
    "version": "2.16.01-1build1"
  },
  {
    "architecture": "amd64",
    "bytes": 128926,
    "filename": "pool/universe/n/ninja-build/ninja-build_1.11.1-2_amd64.deb",
    "installed_bytes": 363520,
    "package": "ninja-build",
    "previous": None,
    "sha256": "6a17f76a0f75586f1292f6c61a9b07fd0dec963baf6a102b17673f601c6b323a",
    "version": "1.11.1-2"
  },
  {
    "architecture": "amd64",
    "bytes": 20730,
    "filename": "pool/main/p/pkgconf/pkgconf-bin_1.8.1-2build1_amd64.deb",
    "installed_bytes": 82944,
    "package": "pkgconf-bin",
    "previous": None,
    "sha256": "7a812f05ee1610154b433e2ad54f6e4163fcbb306b9fb31afe959afb2e5e1545",
    "version": "1.8.1-2build1"
  },
  {
    "architecture": "amd64",
    "bytes": 16790,
    "filename": "pool/main/p/pkgconf/pkgconf_1.8.1-2build1_amd64.deb",
    "installed_bytes": 66560,
    "package": "pkgconf",
    "previous": None,
    "sha256": "834a58031069d97d7cfb8b2f5bfd5effc69cecf7f30cc362071875f1f8dc1828",
    "version": "1.8.1-2build1"
  },
  {
    "architecture": "amd64",
    "bytes": 7264,
    "filename": "pool/main/p/pkgconf/pkg-config_1.8.1-2build1_amd64.deb",
    "installed_bytes": 29696,
    "package": "pkg-config",
    "previous": None,
    "sha256": "16bda455d9216da31ad55d72df5a7380cb9d5ac32a2393941cab262a4e5b526f",
    "version": "1.8.1-2build1"
  },
  {
    "architecture": "amd64",
    "bytes": 174454,
    "filename": "pool/main/u/unzip/unzip_6.0-28ubuntu4.1_amd64.deb",
    "installed_bytes": 384000,
    "package": "unzip",
    "previous": None,
    "sha256": "a505b9d491386167bd8e14e3383315a4a7d6539e4406745901ccf009a7988271",
    "version": "6.0-28ubuntu4.1"
  },
  {
    "architecture": "amd64",
    "bytes": 175912,
    "filename": "pool/main/z/zip/zip_3.0-13ubuntu0.3_amd64.deb",
    "installed_bytes": 548864,
    "package": "zip",
    "previous": None,
    "sha256": "f4a0f2b04dc371f4a0177ffabcbbcf4b5043a60b28a51419e80fabf2707361be",
    "version": "3.0-13ubuntu0.3"
  }
]
TOTAL = 91443642
MAX_SECONDS = 1800
MAX_TAR = 512 * 1024**2
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def private(p):
    s = p.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid() and not s.st_mode & 0o077, "PRIVATE_DIR")
    return p


def regular(p, size):
    s = p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and s.st_nlink == 1
         and not s.st_mode & 0o022 and s.st_size == size, "FILE_IDENTITY")


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def once(p, data):
    with p.open("x", encoding="utf-8") as f:
        json.dump(data, f, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def parse_version(code, raw):
    if code == 1 and raw == "":
        return None
    need(code == 0, "DPKG_QUERY")
    raw = raw.rstrip("\n")
    need("\n" not in raw and "\r" not in raw and raw.count("\t") == 1, "DPKG_FORMAT")
    state, version = raw.split("\t", 1)
    need(state in ("installed", "config-files", "not-installed"), "DPKG_STATE")
    need((not version and state == "not-installed") or re.fullmatch(r"[A-Za-z0-9.+:~\-]+", version), "DPKG_VERSION")
    return version if state == "installed" else None


def current_version(name):
    p = subprocess.run(["/usr/bin/dpkg-query", "-W", "-f=${db:Status-Status}\\t${Version}\\n", name],
                       env=ENV, capture_output=True, text=True, timeout=15)
    return parse_version(p.returncode, p.stdout)


def parser_self_test():
    cases = [
        (0, "installed\t2.39-0ubuntu8.8\n", "2.39-0ubuntu8.8"),
        (0, "not-installed\t\n", None),
        (0, "not-installed\t", None),
        (0, "config-files\t1.0\n", None),
        (1, "", None),
        (0, "installed\t\n", "ERR"),
        (0, "unpacked\t1.0\n", "ERR"),
        (0, "installed", "ERR"),
        (0, "installed\t1\ninstalled\t2\n", "ERR"),
        (2, "", "ERR"),
        (1, "installed\t1", "ERR"),
        (0, "installed\t1:1.2~3+4-5\n", "1:1.2~3+4-5"),
    ]
    for code, raw, expected in cases:
        try:
            actual = parse_version(code, raw)
        except ValueError:
            actual = "ERR"
        need(actual == expected, "PARSER_REGRESSION")
    return len(cases)


def validate_plan(rows):
    need(len(rows) == 60 and len({r["package"] for r in rows}) == 60
         and len({r["filename"] for r in rows}) == 60
         and sum(r["bytes"] for r in rows) == TOTAL, "PLAN_TOTAL")
    for r in rows:
        need(re.fullmatch(r"[a-z0-9][a-z0-9+.-]*", r["package"])
             and r["architecture"] in ("amd64", "all")
             and re.fullmatch(r"pool/(main|universe)/[A-Za-z0-9+._~%/-]+\.deb", r["filename"])
             and all(x not in ("", ".", "..") for x in r["filename"].split("/"))
             and re.fullmatch(r"[a-f0-9]{64}", r["sha256"])
             and 0 < r["bytes"] <= 32*1024**2, "PLAN_ROW")
    need({r["package"]: (r["previous"], r["version"]) for r in rows if r["previous"]} ==
         {n: ("2.39-0ubuntu8.8", "2.39-0ubuntu8.12") for n in ("libc6", "libc-bin", "locales")}, "UPGRADE_SCOPE")


def inspect(path, row, work, deadline):
    fields = subprocess.check_output(["/usr/bin/dpkg-deb", "-f", str(path), "Package", "Version", "Architecture"],
                                     env=ENV, text=True, timeout=20)
    need(all(": " in line for line in fields.splitlines()), "DEB_FIELD_FORMAT")
    parsed = dict(line.split(": ", 1) for line in fields.splitlines())
    need(parsed == {"Package": row["package"], "Version": row["version"], "Architecture": row["architecture"]}, "DEB_FIELDS")
    def limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_TAR, MAX_TAR))
    notices, links = [], []
    # Decompress data to an anonymous temporary file; never extract or run members.
    with tempfile.TemporaryFile(dir=work) as tmp:
        remain = min(90, int(deadline-time.monotonic()))
        need(remain > 0, "INSPECTION_DEADLINE")
        subprocess.run(["/usr/bin/dpkg-deb", "--fsys-tarfile", str(path)], env=ENV, stdout=tmp,
                       stderr=subprocess.DEVNULL, timeout=remain, check=True, preexec_fn=limit)
        tmp.seek(0)
        with tarfile.open(fileobj=tmp, mode="r:") as tar:
            count = 0
            for m in tar:
                count += 1
                need(count <= 100000, "TAR_MEMBER_CAP")
                name = m.name.removeprefix("./").rstrip("/")
                parts = name.split("/")
                if parts[:3] != ["usr", "share", "doc"] or len(parts) < 4:
                    continue
                if len(parts) == 4 and (m.issym() or m.islnk()):
                    links.append({"path": name, "target": m.linkname})
                elif len(parts) >= 5 and re.match(r"^(copyright|licen[cs]e|copying|notice)([._-].*)?$", parts[-1], re.I):
                    if m.issym() or m.islnk():
                        links.append({"path": name, "target": m.linkname})
                    elif m.isfile():
                        need(0 < m.size <= 2*1024**2 and len(notices) < 100, "NOTICE_CAP")
                        with tar.extractfile(m) as f:
                            data = f.read(m.size + 1)
                        need(len(data) == m.size, "NOTICE_SIZE")
                        txt = data.decode("utf-8", "replace")
                        labels = sorted(set(line[:200] for line in txt.splitlines() if re.match(r"^License:", line, re.I)))
                        notices.append({"path": name, "sha256": hashlib.sha256(data).hexdigest(),
                                        "bytes": len(data), "license_fields": labels[:100],
                                        "preview": [line[:300] for line in txt.splitlines()[:8]]})
    return {"package": row["package"], "version": row["version"], "sha256": row["sha256"],
            "bytes": row["bytes"], "notices": notices, "notice_links": links}



# The recovery transport and journal below are the exact tested core,
# embedded without changes. The WSL orchestration is separately reviewed.
"""Bounded per-package recovery, no dynamic commands or package installation."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import time

TRANSIENT = {6, 7, 18, 28, 52, 55, 56}


class Refusal(RuntimeError):
    pass


def require(ok, reason):
    if not ok:
        raise Refusal(reason)


def plain(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
            and not st.st_mode & 0o022, "FILE_IDENTITY")
    return st


def matches(path, row):
    if not os.path.lexists(path):
        return False
    if plain(path).st_size != row["bytes"]:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == row["sha256"]


def write_once(path, record):
    with path.open("x", encoding="utf-8") as f:
        json.dump(record, f, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    sync_dir(path.parent)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def curl_transfer(url, part, size, seconds):
    def limit():
        resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
    with part.open("xb") as out:
        p = subprocess.run(["/usr/bin/curl", "--disable", "--silent", "--show-error", "--fail",
                            "--proto", "=https", "--noproxy", "*", "--max-redirs", "0", "--retry", "0",
                            "--connect-timeout", "15", "--max-time", str(seconds), "--max-filesize", str(size),
                            "--header", "Accept-Encoding: identity", "--output", "-", "--url", url],
                           stdout=out, stderr=subprocess.DEVNULL,
                           env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, timeout=seconds+5, preexec_fn=limit)
        out.flush()
        os.fsync(out.fileno())
    return p.returncode


def recover(row, dest, journal, deadline, transfer=curl_transfer):
    name = row["package"]
    require(re.fullmatch(r"[a-z0-9][a-z0-9+.-]*", name), "PACKAGE_NAME")
    require(re.fullmatch(r"pool/(main|universe)/[A-Za-z0-9+._~%/-]+\.deb", row["filename"])
            and all(x not in ("", ".", "..") for x in row["filename"].split("/")), "PACKAGE_PATH")
    require(dest.name == row["filename"].rsplit("/", 1)[1], "DESTINATION_NAME")
    require(type(row["bytes"]) is int and 0 < row["bytes"] <= 32*1024**2
            and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "PACKAGE_IDENTITY")
    if os.path.lexists(dest):
        require(matches(dest, row), "EXISTING_BODY_MISMATCH")
        return "REUSED"
    for attempt in (1, 2):
        stem = journal / (name + "." + str(attempt))
        start = stem.with_suffix(stem.suffix + ".start.json")
        result = stem.with_suffix(stem.suffix + ".result.json")
        part = stem.with_suffix(stem.suffix + ".partial")
        if os.path.lexists(start):
            plain(start)
            require(json.loads(start.read_text()) == {"package": name, "attempt": attempt, "sha256": row["sha256"]}, "START_CONFLICT")
            if os.path.lexists(part) and matches(part, row):
                if os.path.lexists(result):
                    plain(result)
                    require(json.loads(result.read_text()) == {"code": 0, "bytes": row["bytes"]}, "RESULT_CONFLICT")
                else:
                    raise Refusal("UNKNOWN_TRANSFER_NO_REPLAY")
                os.link(part, dest)
                sync_dir(dest.parent)
                part.unlink()
                sync_dir(part.parent)
                return "RECOVERED"
            require(os.path.lexists(result) and os.path.lexists(part), "UNKNOWN_TRANSFER_NO_REPLAY")
            plain(result)
            record = json.loads(result.read_text())
            require(record == {"code": record.get("code"), "bytes": plain(part).st_size}
                    and type(record["code"]) is int and record["code"] in TRANSIENT
                    and record["bytes"] < row["bytes"], "PRIOR_TRANSFER_NOT_RETRYABLE")
            continue
        require(not os.path.lexists(result) and not os.path.lexists(part), "JOURNAL_CONFLICT")
        seconds = min(180, int(deadline-time.monotonic())-5)
        require(seconds > 0, "DEADLINE")
        write_once(start, {"package": name, "attempt": attempt, "sha256": row["sha256"]})
        code = transfer("https://archive.ubuntu.com/ubuntu/" + row["filename"], part, row["bytes"], seconds)
        size = plain(part).st_size
        write_once(result, {"code": code, "bytes": size})
        if code == 0:
            require(matches(part, row), "BODY_INTEGRITY")
            os.link(part, dest)
            sync_dir(dest.parent)
            part.unlink()
            sync_dir(part.parent)
            return "DOWNLOADED"
        require(code in TRANSIENT and size < row["bytes"], "TRANSFER_NOT_RETRYABLE")
    raise Refusal("RETRY_EXHAUSTED")


RETAIN = {"libc6", "libc-bin", "autoconf-archive", "m4", "flex"}
PARTIAL_NAME = "locales_2.39-0ubuntu8.12_all.deb.partial"
PARTIAL_SIZE = 4063196
PARTIAL_HASH = "bdd4863ff737b9f9853d778741030254b730fff4839848ecde33ca403a500118"
RECOVERY_BYTES = 86271906
SESSION_SECONDS = 3600
RECOVERY_SECONDS = 7200


def main():
    global STAGE, PACKAGE
    STAGE = "SELF_TEST"
    parser_checks = parser_self_test()
    STAGE = "ENVIRONMENT"
    need(sys.platform == "linux" and os.getuid() != 0 and platform.machine() == "x86_64"
         and os.environ.get("WSL_DISTRO_NAME") == "Ubuntu-24.04"
         and "microsoft-standard-wsl2" in platform.release().lower(), "WSL_SCOPE")
    need(re.search(r'^ID="?ubuntu"?$', Path("/etc/os-release").read_text(), re.M)
         and re.search(r'^VERSION_ID="?24\.04"?$', Path("/etc/os-release").read_text(), re.M), "NOBLE_SCOPE")
    os.umask(0o077)
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve() == home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+", str(home)), "HOME_SCOPE")
    base = private(home / "PilotODIN-DevBridge-v2")
    attempts = private(base / "attempts")
    old = private(base / "native-archives-20261201")
    old_debs = private(old / "debs")
    need(shutil.disk_usage(base).free >= 8*1024**3, "DISK_FLOOR")
    validate_plan(ROWS)
    need(sum(r["bytes"] for r in ROWS if r["package"] not in RETAIN) == RECOVERY_BYTES, "RECOVERY_BUDGET")
    work = base / "native-recovery-v21-20261201"
    marker = attempts / (OP + ".started.json")
    receipt = attempts / (OP + ".result.json")
    lock = base / "stage.lock"
    regular(lock, 2)
    with lock.open("rb") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        STAGE = "CUSTODY"
        previous_marker = attempts / (PREVIOUS_OP + ".started.json")
        plain(previous_marker)
        need(json.loads(previous_marker.read_text()) == {"operation": PREVIOUS_OP, "count": 60, "bytes": TOTAL}, "PRIOR_MARKER")
        need(not os.path.lexists(attempts / (PREVIOUS_OP + ".result.json")), "PRIOR_RECEIPT_CONFLICT")
        need({p.name for p in old_debs.iterdir()} == {r["filename"].rsplit("/", 1)[1] for r in ROWS if r["package"] in RETAIN} | {PARTIAL_NAME}, "PRIOR_ARCHIVE_SET")
        need({p.name for p in old.glob("*.json")} == {n+".json" for n in RETAIN}, "PRIOR_NOTICE_SET")
        part = old_debs / PARTIAL_NAME
        regular(part, PARTIAL_SIZE)
        need(sha(part) == PARTIAL_HASH, "PRIOR_PARTIAL_CHANGED")
        for row in ROWS:
            PACKAGE = row["package"]
            if PACKAGE in RETAIN:
                need(matches(old_debs / row["filename"].rsplit("/",1)[1], row), "RETAINED_BODY_MISMATCH")
            STAGE = "BASELINE"
            need(current_version(PACKAGE) == row["previous"], "INSTALLED_BASELINE_DRIFT")
            STAGE = "CUSTODY"
        PACKAGE = None
        STAGE = "RESERVE"
        if os.path.lexists(marker):
            plain(marker)
            m = json.loads(marker.read_text())
            need(m.get("operation") == OP and type(m.get("expires")) is int
                 and m.get("bytes") == RECOVERY_BYTES and m.get("requests") == 110, "RECOVERY_MARKER")
            need(not os.path.lexists(receipt), "TERMINAL_RECEIPT_NO_REPLAY")
            private(work)
        else:
            need(not os.path.lexists(work) and not os.path.lexists(receipt), "NO_REPLAY")
            m = {"operation": OP, "expires": int(time.time()) + RECOVERY_SECONDS,
                 "bytes": RECOVERY_BYTES, "requests": 110}
            write_once(marker, m)
            work.mkdir(mode=0o700)
            for name in ("debs", "journal", "notices"):
                (work/name).mkdir(mode=0o700)
            sync_dir(work)
            sync_dir(base)
        dest = private(work / "debs")
        journal = private(work / "journal")
        notices = private(work / "notices")
        remaining = min(SESSION_SECONDS, m["expires"] - time.time())
        need(remaining > 0, "RECOVERY_EXPIRED")
        deadline = time.monotonic() + remaining
        expected = {r["filename"].rsplit("/",1)[1] for r in ROWS if r["package"] not in RETAIN}
        need(all(p.name in expected for p in dest.iterdir()), "UNEXPECTED_RECOVERY_BODY")
        inspected = []
        for row in ROWS:
            PACKAGE = row["package"]
            name = row["filename"].rsplit("/", 1)[1]
            STAGE = "TRANSFER"
            p = old_debs / name if PACKAGE in RETAIN else dest / name
            if PACKAGE in RETAIN:
                action = "REUSED"
            else:
                action = recover(row, p, journal, deadline)
            STAGE = "INSPECT"
            need(matches(p,row), "BODY_RECHECK")
            item = inspect(p, row, work, deadline)
            out = notices / (PACKAGE + ".json")
            if os.path.lexists(out):
                plain(out)
                need(json.loads(out.read_text()) == item, "NOTICE_RECEIPT_CONFLICT")
            else:
                write_once(out,item)
            inspected.append(item)
            print("VERIFIED " + PACKAGE + " " + action, file=sys.stderr, flush=True)
        STAGE = "FINAL_RECEIPT"
        PACKAGE = None
        need(len(inspected)==60 and sum(x["bytes"] for x in inspected)==TOTAL, "RECEIPT_TOTAL")
        result = {"operation":OP,"status":"PASS_ARCHIVES_STAGED_NOTICE_REVIEW_PENDING",
                  "packages":inspected,"package_count":60,"archive_bytes":TOTAL,
                  "retained_original":5,"installation":"NOT_PERFORMED",
                  "parser_checks":parser_checks,"acceptance_credit":0}
        write_once(receipt,result)
        print(json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        reason = str(exc) if isinstance(exc,(ValueError,Refusal)) and re.fullmatch(r"[A-Z0-9_]+",str(exc)) else type(exc).__name__
        print(json.dumps({"operation":OP,"status":"STOP","reason":reason,"stage":STAGE,
                          "package":PACKAGE,"exception_type":type(exc).__name__,"acceptance_credit":0},sort_keys=True))
        sys.exit(1)
