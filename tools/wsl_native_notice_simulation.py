"""Read-only exact archive notice review and offline APT simulation; no sudo."""
import hashlib
import json
import os
from pathlib import Path
import platform
import pwd
import re
import resource
import stat
import subprocess
import sys
import tarfile
import tempfile
import fcntl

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

EXPECTED = [
  {
    "package": "libc6",
    "notices": [
      {
        "path": "usr/share/doc/libc6/copyright",
        "bytes": 26462,
        "sha256": "d3c95b56fa33e28b57860580f0baf4e4f4de2a268a2b80f1d031a5191bade265"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libc-bin",
    "notices": [
      {
        "path": "usr/share/doc/libc-bin/copyright",
        "bytes": 26462,
        "sha256": "d3c95b56fa33e28b57860580f0baf4e4f4de2a268a2b80f1d031a5191bade265"
      }
    ],
    "notice_links": []
  },
  {
    "package": "autoconf-archive",
    "notices": [
      {
        "path": "usr/share/doc/autoconf-archive/copyright",
        "bytes": 103297,
        "sha256": "62e0689d16125a72ab2adaf6161f0b4ccb22ef5159e11cedc15adaf495f24659"
      }
    ],
    "notice_links": []
  },
  {
    "package": "m4",
    "notices": [
      {
        "path": "usr/share/doc/m4/copyright",
        "bytes": 1971,
        "sha256": "9438e0cbd4cf2121d2a9b61f42b1aaf765788dc3454983c55f2107cfe504f11c"
      },
      {
        "path": "usr/share/doc/m4/examples/COPYING",
        "bytes": 379,
        "sha256": "d8e7f2f3bb0008142a615fa26a84ce293c59c0b969dcb2636836bda33d66dcd7"
      }
    ],
    "notice_links": []
  },
  {
    "package": "flex",
    "notices": [
      {
        "path": "usr/share/doc/flex/copyright",
        "bytes": 25695,
        "sha256": "908e7be25f1d5848fc378b76bdbaed59f3d1e19ae61fdeb9d1ad12640bf0e078"
      }
    ],
    "notice_links": []
  },
  {
    "package": "locales",
    "notices": [
      {
        "path": "usr/share/doc/locales/copyright",
        "bytes": 26462,
        "sha256": "d3c95b56fa33e28b57860580f0baf4e4f4de2a268a2b80f1d031a5191bade265"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libuv1t64",
    "notices": [
      {
        "path": "usr/share/doc/libuv1t64/copyright",
        "bytes": 30747,
        "sha256": "27795634f1af1f3db5e8ebb51dc449fa8218f26bbf269eb7bea88997f74c6299"
      }
    ],
    "notice_links": []
  },
  {
    "package": "autoconf",
    "notices": [
      {
        "path": "usr/share/doc/autoconf/copyright",
        "bytes": 12692,
        "sha256": "d822b375423da3a916abc761c1b60654fe67f62c5a14610366d46e63747a6378"
      }
    ],
    "notice_links": []
  },
  {
    "package": "autotools-dev",
    "notices": [
      {
        "path": "usr/share/doc/autotools-dev/copyright",
        "bytes": 1605,
        "sha256": "36a496cc3b061be451c51a7373b567664eda2695703b6546fa7fd3d2d59e5c74"
      }
    ],
    "notice_links": []
  },
  {
    "package": "automake",
    "notices": [
      {
        "path": "usr/share/doc/automake/copyright",
        "bytes": 3012,
        "sha256": "a12a33dfd1dab0d8d110f249305a08076687c3c093d7f143ec8fd8379299e269"
      }
    ],
    "notice_links": []
  },
  {
    "package": "bison",
    "notices": [
      {
        "path": "usr/share/doc/bison/copyright",
        "bytes": 776,
        "sha256": "0870e455b94b9043e84948624d3368d9a45d10674ae4398762b99bb2c328dffd"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libarchive13t64",
    "notices": [
      {
        "path": "usr/share/doc/libarchive13t64/copyright",
        "bytes": 22412,
        "sha256": "21e7f99bb2808ddf4ac9cb7126a9af6e130d4342f2bcafdbe84fe9e4344cf4c0"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libjsoncpp25",
    "notices": [
      {
        "path": "usr/share/doc/libjsoncpp25/copyright",
        "bytes": 3983,
        "sha256": "9304db2aec23318d436229b9268268db96829dc4117ac6cd10d2a59ecd95a6cf"
      }
    ],
    "notice_links": []
  },
  {
    "package": "librhash0",
    "notices": [
      {
        "path": "usr/share/doc/librhash0/copyright",
        "bytes": 1240,
        "sha256": "f0aaef8266168387d80f2b2ca8f69be2f0ea6a8c5161192abcd439f7672dd218"
      }
    ],
    "notice_links": []
  },
  {
    "package": "cmake-data",
    "notices": [
      {
        "path": "usr/share/doc/cmake-data/copyright",
        "bytes": 29660,
        "sha256": "ed2e72f679bea8d5e0897f785c3b90a7a105adfbf5e3757e9f278d5cdc22b0e5"
      }
    ],
    "notice_links": []
  },
  {
    "package": "cmake",
    "notices": [
      {
        "path": "usr/share/doc/cmake/copyright",
        "bytes": 29660,
        "sha256": "ed2e72f679bea8d5e0897f785c3b90a7a105adfbf5e3757e9f278d5cdc22b0e5"
      }
    ],
    "notice_links": []
  },
  {
    "package": "gcc-13-base",
    "notices": [
      {
        "path": "usr/share/doc/gcc-13-base/copyright",
        "bytes": 69100,
        "sha256": "08c6f3dee4c19aa1e57eb7d4ad45829b2e99656313bd07fa0922e2553f500be5"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libisl23",
    "notices": [
      {
        "path": "usr/share/doc/libisl23/copyright",
        "bytes": 7035,
        "sha256": "fb1ea085945df53c756939eecf5d9bf4072316538bc3b314a5408350b679a637"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libmpc3",
    "notices": [
      {
        "path": "usr/share/doc/libmpc3/copyright",
        "bytes": 743,
        "sha256": "80763e4cca3963670637b98abff467ee09b83d1737d683ad5ccfb1e919bea94b"
      }
    ],
    "notice_links": []
  },
  {
    "package": "cpp-13-x86-64-linux-gnu",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/cpp-13-x86-64-linux-gnu",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "cpp-13",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/cpp-13",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "cpp-x86-64-linux-gnu",
    "notices": [
      {
        "path": "usr/share/doc/cpp-x86-64-linux-gnu/copyright",
        "bytes": 2196,
        "sha256": "156004744edbf17a975f0004ac4a9295b160ab403d646c445235711255ca9ff8"
      }
    ],
    "notice_links": []
  },
  {
    "package": "cpp",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/cpp",
        "target": "cpp-x86-64-linux-gnu"
      }
    ]
  },
  {
    "package": "libcc1-0",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libcc1-0",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libgomp1",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libgomp1",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libitm1",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libitm1",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libatomic1",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libatomic1",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libasan8",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libasan8",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "liblsan0",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/liblsan0",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libtsan2",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libtsan2",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libubsan1",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libubsan1",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libhwasan0",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libhwasan0",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libquadmath0",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libquadmath0",
        "target": "gcc-14-base"
      }
    ]
  },
  {
    "package": "libgcc-13-dev",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libgcc-13-dev",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "gcc-13-x86-64-linux-gnu",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/gcc-13-x86-64-linux-gnu",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "gcc-13",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/gcc-13",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "gcc-x86-64-linux-gnu",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/gcc-x86-64-linux-gnu",
        "target": "cpp-x86-64-linux-gnu"
      }
    ]
  },
  {
    "package": "gcc",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/gcc",
        "target": "cpp-x86-64-linux-gnu"
      }
    ]
  },
  {
    "package": "libc-dev-bin",
    "notices": [
      {
        "path": "usr/share/doc/libc-dev-bin/copyright",
        "bytes": 26462,
        "sha256": "d3c95b56fa33e28b57860580f0baf4e4f4de2a268a2b80f1d031a5191bade265"
      }
    ],
    "notice_links": []
  },
  {
    "package": "linux-libc-dev",
    "notices": [
      {
        "path": "usr/share/doc/linux-libc-dev/copyright",
        "bytes": 1292,
        "sha256": "4ab34baa23c94237ffef144c80348b982d2d8e814c46b3a6a3538a706ef26114"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libcrypt-dev",
    "notices": [
      {
        "path": "usr/share/doc/libcrypt-dev/copyright",
        "bytes": 6010,
        "sha256": "5a5e7ca0e9f3f9679977e3a3e9ede45ad92885a3297ea78e766979f9866c5a16"
      }
    ],
    "notice_links": []
  },
  {
    "package": "rpcsvc-proto",
    "notices": [
      {
        "path": "usr/share/doc/rpcsvc-proto/copyright",
        "bytes": 9336,
        "sha256": "e4ad18547554bdcb4e5290c2bf562d4c891748524b38740509c14a2a3f7f5418"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libc6-dev",
    "notices": [
      {
        "path": "usr/share/doc/libc6-dev/copyright",
        "bytes": 26462,
        "sha256": "d3c95b56fa33e28b57860580f0baf4e4f4de2a268a2b80f1d031a5191bade265"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libstdc++-13-dev",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/libstdc++-13-dev",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "g++-13-x86-64-linux-gnu",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/g++-13-x86-64-linux-gnu",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "g++-13",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/g++-13",
        "target": "gcc-13-base"
      }
    ]
  },
  {
    "package": "g++-x86-64-linux-gnu",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/g++-x86-64-linux-gnu",
        "target": "cpp-x86-64-linux-gnu"
      }
    ]
  },
  {
    "package": "g++",
    "notices": [],
    "notice_links": [
      {
        "path": "usr/share/doc/g++",
        "target": "cpp-x86-64-linux-gnu"
      }
    ]
  },
  {
    "package": "gperf",
    "notices": [
      {
        "path": "usr/share/doc/gperf/copyright",
        "bytes": 2088,
        "sha256": "e6c7cd6ca9acd7ae0795356401851e32ebe32973f9e0a1170e1950b42d22fe8b"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libpkgconf3",
    "notices": [
      {
        "path": "usr/share/doc/libpkgconf3/copyright",
        "bytes": 7501,
        "sha256": "676c75e54ff7e3b9892940fbf1b31763cb6f2a6527a5607a3640ac59a2441fba"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libtool",
    "notices": [
      {
        "path": "usr/share/doc/libtool/copyright",
        "bytes": 2099,
        "sha256": "89186d1b870fc70e23f3cac2ccfa657c1697a53c1386e85dbaaa2042d4b76048"
      }
    ],
    "notice_links": []
  },
  {
    "package": "libtool-bin",
    "notices": [
      {
        "path": "usr/share/doc/libtool-bin/copyright",
        "bytes": 2099,
        "sha256": "89186d1b870fc70e23f3cac2ccfa657c1697a53c1386e85dbaaa2042d4b76048"
      }
    ],
    "notice_links": []
  },
  {
    "package": "make",
    "notices": [
      {
        "path": "usr/share/doc/make/copyright",
        "bytes": 2093,
        "sha256": "16deb73e706ec72758ce5e079a80d1aab17f3834449da9b718c4a4b60eb1f6ec"
      }
    ],
    "notice_links": []
  },
  {
    "package": "nasm",
    "notices": [
      {
        "path": "usr/share/doc/nasm/copyright",
        "bytes": 3046,
        "sha256": "cc42d1d93aedec675ce979cd2a7ae6ad280219be43f63683dfc96388b8c5cc81"
      }
    ],
    "notice_links": []
  },
  {
    "package": "ninja-build",
    "notices": [
      {
        "path": "usr/share/doc/ninja-build/copyright",
        "bytes": 1350,
        "sha256": "1134fe05b5a52ce2a81fb233e421655bb45e5f5db74164478ea85343baf52b86"
      }
    ],
    "notice_links": []
  },
  {
    "package": "pkgconf-bin",
    "notices": [
      {
        "path": "usr/share/doc/pkgconf-bin/copyright",
        "bytes": 7501,
        "sha256": "676c75e54ff7e3b9892940fbf1b31763cb6f2a6527a5607a3640ac59a2441fba"
      }
    ],
    "notice_links": []
  },
  {
    "package": "pkgconf",
    "notices": [
      {
        "path": "usr/share/doc/pkgconf/copyright",
        "bytes": 7501,
        "sha256": "676c75e54ff7e3b9892940fbf1b31763cb6f2a6527a5607a3640ac59a2441fba"
      }
    ],
    "notice_links": []
  },
  {
    "package": "pkg-config",
    "notices": [
      {
        "path": "usr/share/doc/pkg-config/copyright",
        "bytes": 7501,
        "sha256": "676c75e54ff7e3b9892940fbf1b31763cb6f2a6527a5607a3640ac59a2441fba"
      }
    ],
    "notice_links": []
  },
  {
    "package": "unzip",
    "notices": [
      {
        "path": "usr/share/doc/unzip/copyright",
        "bytes": 4082,
        "sha256": "aacc60ee90cc889820675362044cce73adf6bd97ed39cf847bb902ccdf6a4b63"
      }
    ],
    "notice_links": []
  },
  {
    "package": "zip",
    "notices": [
      {
        "path": "usr/share/doc/zip/copyright",
        "bytes": 3811,
        "sha256": "03733b4bcdbe83fc4a2d087d3eed34f70c4de08f833eb24a7075b76e80ee8c8d"
      }
    ],
    "notice_links": []
  }
]
OP = "P4-WSL-V21-NATIVE-NOTICE-SIMULATION-20261201"
ENV = {"PATH":"/usr/bin:/bin","LC_ALL":"C"}
RETAIN = {"libc6","libc-bin","autoconf-archive","m4","flex"}

"""Pure offline APT transaction/evidence guards; never execute an installer."""
import re


class GateError(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise GateError(reason)


NAME = r'[a-z0-9][a-z0-9+.-]*'
VERSION = r'[A-Za-z0-9.+:~\-]+'
ARCH = r'[a-z0-9][a-z0-9-]*'
EVENT = re.compile(rf'(Inst|Conf) ({NAME})(?::({ARCH}))?(?: \[({VERSION})\])? \(({VERSION}) [^\r\n]*\[({ARCH})\]\)')


def plan_map(rows):
    result = {}
    for r in rows:
        n, a, v, p = (r[k] for k in ('package', 'architecture', 'version', 'previous'))
        need(re.fullmatch(NAME, n) and a in ('amd64', 'all') and re.fullmatch(VERSION, v)
             and (p is None or re.fullmatch(VERSION, p)), 'PLAN_IDENTITY')
        need(n not in result, 'DUPLICATE_PLAN_PACKAGE')
        result[n] = (a, v, p)
    need(bool(result), 'EMPTY_PLAN')
    return result


def check_simulation(text, rows):
    expected = plan_map(rows)
    seen = {'Inst': set(), 'Conf': set()}
    for line in text.splitlines():
        if line.startswith(('Remv ', 'Purg ')):
            raise GateError('REMOVAL_REFUSED')
        if not line.startswith(('Inst ', 'Conf ')):
            continue
        m = EVENT.fullmatch(line)
        need(m is not None, 'SOLVER_EVENT_FORMAT')
        action, name, suffix, prior, version, arch = m.groups()
        need(name in expected and name not in seen[action], 'UNEXPECTED_OR_DUPLICATE_EVENT')
        ea, ev, ep = expected[name]
        need(arch == ea and suffix in (None, ea) and version == ev, 'SOLVER_IDENTITY_DRIFT')
        need(prior == (ep if action == 'Inst' else None), 'SOLVER_BASELINE_DRIFT')
        seen[action].add(name)
    need(seen['Inst'] == seen['Conf'] == set(expected), 'INCOMPLETE_TRANSACTION')
    return {'packages': len(expected), 'upgrades': sum(p is not None for _, _, p in expected.values()), 'removals': 0}


def inventory(text):
    found = {}
    for line in text.splitlines():
        fields = line.split('\t')
        need(len(fields) == 4, 'INVENTORY_FORMAT')
        binary, state, version, arch = fields
        name, sep, suffix = binary.partition(':')
        need(re.fullmatch(NAME, name) and re.fullmatch(ARCH, arch) and (not sep or suffix == arch), 'INVENTORY_IDENTITY')
        need(state in ('installed', 'config-files', 'not-installed'), 'DIRTY_DPKG_STATE')
        if state != 'installed':
            continue
        need(re.fullmatch(VERSION, version) and (name, arch) not in found, 'INVENTORY_VERSION')
        found[name, arch] = version
    return found


def expected_after(before, rows):
    wanted = dict(before)
    expected = plan_map(rows)
    for name, (arch, version, prior) in expected.items():
        need(not any(n == name and a != arch for n, a in before), 'UNEXPECTED_PACKAGE_ARCHITECTURE')
        need(before.get((name, arch)) == prior, 'PACKAGE_BASELINE_DRIFT')
        wanted[name, arch] = version
    return wanted


def check_delta(before, after, rows):
    wanted = expected_after(before, rows)
    need(after == wanted, 'UNEXPECTED_INSTALLED_PACKAGE_DELTA')
    return {'packages': len(rows), 'other_installed_package_changes': 0}


def run(args, seconds=60):
    return subprocess.run(args,env=ENV,capture_output=True,text=True,timeout=seconds,check=True).stdout

def owned(path, size=None):
    s=path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_nlink==1 and not s.st_mode & 0o022 and (size is None or s.st_size==size),"FILE_CUSTODY")

def private(path):
    s=path.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode & 0o077,"DIRECTORY_CUSTODY")
    return path

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def collect(p,row,expected,work,texts):
    owned(p,row["bytes"])
    need(sha(p)==row["sha256"],"BODY_HASH")
    fields=run(["/usr/bin/dpkg-deb","-f",str(p),"Package","Version","Architecture"])
    need(dict(line.split(": ",1) for line in fields.splitlines())=={k:row[v] for k,v in (("Package","package"),("Version","version"),("Architecture","architecture"))},"DEB_FIELDS")
    wanted={n["path"]:n for n in expected["notices"]}
    links={n["path"]:n["target"] for n in expected["notice_links"]}
    seen=set()
    seen_links=set()
    def limit():
        resource.setrlimit(resource.RLIMIT_FSIZE,(512*1024**2,512*1024**2))
    with tempfile.TemporaryFile(dir=work) as tmp:
        subprocess.run(["/usr/bin/dpkg-deb","--fsys-tarfile",str(p)],env=ENV,stdout=tmp,stderr=subprocess.DEVNULL,timeout=90,check=True,preexec_fn=limit)
        tmp.seek(0)
        with tarfile.open(fileobj=tmp,mode="r:") as tar:
            for i,m in enumerate(tar):
                need(i<100000,"TAR_CAP")
                name=m.name.removeprefix("./").rstrip("/")
                if name in wanted:
                    n=wanted[name]
                    need(name not in seen and m.isfile() and m.size==n["bytes"] and 0<m.size<=2*1024**2,"NOTICE_IDENTITY")
                    with tar.extractfile(m) as f:
                        data=f.read(m.size+1)
                    need(hashlib.sha256(data).hexdigest()==n["sha256"],"NOTICE_HASH")
                    texts.setdefault(n["sha256"],{"bytes":len(data),"text":data.decode("utf-8","replace")})
                    seen.add(name)
                if name in links:
                    need(name not in seen_links and (m.issym() or m.islnk()) and m.linkname==links[name],"NOTICE_LINK")
                    seen_links.add(name)
    need(seen==set(wanted) and seen_links==set(links),"NOTICE_SET")

def main():
    need(os.getuid()!=0 and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04" and "microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
    os.umask(0o077)
    home=Path(pwd.getpwuid(os.getuid()).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=private(home/"PilotODIN-DevBridge-v2")
    old=private(private(base/"native-archives-20261201")/"debs")
    work=private(base/"native-recovery-v21-20261201")
    new=private(work/"debs")
    lock=base/"stage.lock"
    owned(lock,2)
    with lock.open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        texts={}
        paths=[]
        for row,expected in zip(ROWS,EXPECTED,strict=True):
            need(row["package"]==expected["package"],"PLAN_ORDER")
            p=(old if row["package"] in RETAIN else new)/row["filename"].rsplit("/",1)[1]
            collect(p,row,expected,work,texts)
            paths.append(str(p))
        need(len(texts)==29,"NOTICE_TOTAL")
        # Existing package, not a new acquisition or installation.
        ext=Path("/usr/share/doc/gcc-14-base/copyright")
        need(ext.resolve()==ext and ext.is_file() and ext.stat().st_uid==0 and not ext.stat().st_mode&0o022 and 0<ext.stat().st_size<=2*1024**2,"EXTERNAL_NOTICE_CUSTODY")
        version=run(["/usr/bin/dpkg-query","-W","-f=${db:Status-Status}\\t${Version}","gcc-14-base"])
        need(version=="installed\t14.2.0-4ubuntu2~24.04.1","EXTERNAL_NOTICE_VERSION")
        owner=run(["/usr/bin/dpkg-query","-S",str(ext)]).strip()
        need(owner in ("gcc-14-base: "+str(ext),"gcc-14-base:amd64: "+str(ext)),"EXTERNAL_NOTICE_OWNER")
        data=ext.read_bytes()
        ext_hash=hashlib.sha256(data).hexdigest()
        texts.setdefault(ext_hash,{"bytes":len(data),"text":data.decode("utf-8","replace")})
        # Inventory only; do not publish unrelated installed package identities.
        before=inventory(run(["/usr/bin/dpkg-query","-W","-f=${binary:Package}\\t${db:Status-Status}\\t${Version}\\t${Architecture}\\n"]))
        expected_after(before,ROWS)
        events=""
        try:
            sim=run(["/usr/bin/apt-get","-s","--no-download","--no-remove","--no-install-recommends","install",*paths],120)
            events="\n".join(l.replace(str(home),"<private>") for l in sim.splitlines() if l.startswith(("Inst ","Conf ","Remv ","Purg ")))
            solver={"status":"PASS",**check_simulation(events,ROWS)}
        except GateError as e:
            solver={"status":"STOP","reason":str(e)}
        except subprocess.CalledProcessError as e:
            solver={"status":"STOP","reason":"APT_SIMULATION_EXIT","exit":e.returncode}
        except subprocess.TimeoutExpired:
            solver={"status":"STOP","reason":"APT_SIMULATION_TIMEOUT"}
        after=inventory(run(["/usr/bin/dpkg-query","-W","-f=${binary:Package}\\t${db:Status-Status}\\t${Version}\\t${Architecture}\\n"]))
        need(before==after,"SIMULATION_STATE_DRIFT")
        print(json.dumps({"operation":OP,"status":"NOTICE_CONTENTS_COLLECTED","package_count":60,"notice_texts":texts,"external":{"package":"gcc-14-base","version":"14.2.0-4ubuntu2~24.04.1","sha256":ext_hash},"simulation":solver,"events":events,"installation":"NOT_PERFORMED","acceptance_credit":0},ensure_ascii=True,sort_keys=True))

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"operation":OP,"status":"STOP","reason":str(exc) if isinstance(exc,GateError) and re.fullmatch("[A-Z0-9_]+",str(exc)) else type(exc).__name__,"acceptance_credit":0}))
        sys.exit(1)
