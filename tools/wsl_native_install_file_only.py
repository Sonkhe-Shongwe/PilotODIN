"""One-use owner-approved offline native toolchain transaction, Ubuntu-24.04 only."""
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

OP = "P4-WSL-V21-NATIVE-INSTALL-FILE-ONLY-20261201"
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



"""Inactive transaction preparation helpers; no package installation or sudo."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat


def require(ok, code):
    if not ok:
        raise ValueError(code)


def verify_rows(rows):
    require(len(rows) == 60 and len({r['package'] for r in rows}) == 60
            and sum(r['bytes'] for r in rows) == 91443642, 'PLAN_TOTAL')
    require({r['package']: (r['previous'], r['version']) for r in rows if r['previous']} ==
            {n: ('2.39-0ubuntu8.8', '2.39-0ubuntu8.12') for n in ('libc6','libc-bin','locales')}, 'PLAN_UPGRADES')
    names = []
    for r in rows:
        n = r['filename'].rsplit('/', 1)[-1]
        require(re.fullmatch(r'[A-Za-z0-9+._~%-]+\.deb', n) and re.fullmatch(r'[0-9a-f]{64}', r['sha256'])
                and type(r['bytes']) is int and 0 < r['bytes'] <= 32*1024**2, 'PLAN_BODY')
        names.append(n)
    require(len(set(names)) == 60, 'PLAN_DUPLICATE')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def copy_verified(source, target, row, source_uid):
    """Copy from already reviewed cache to protected, exclusively created destination."""
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as inp:
        st = os.fstat(inp.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid == source_uid and st.st_nlink == 1
                and not st.st_mode & 0o022 and st.st_size == row['bytes'], 'SOURCE_IDENTITY')
        with target.open('xb') as out:
            os.fchmod(out.fileno(), 0o644)
            h = hashlib.sha256()
            remaining = row['bytes']
            while remaining:
                chunk = inp.read(min(65536, remaining))
                require(bool(chunk), 'SOURCE_SHORT')
                out.write(chunk)
                h.update(chunk)
                remaining -= len(chunk)
            require(not inp.read(1) and h.hexdigest() == row['sha256'], 'SOURCE_HASH')
            out.flush()
            os.fsync(out.fileno())
    require(digest(target) == row['sha256'], 'COPY_HASH')


def verified_paths(folder, rows, owner):
    root = folder.lstat()
    require(stat.S_ISDIR(root.st_mode) and root.st_uid == owner and not root.st_mode & 0o022, 'STAGE_DIR')
    wanted = {r['filename'].rsplit('/',1)[-1]:r for r in rows}
    require(set(p.name for p in folder.iterdir()) == set(wanted), 'STAGE_SET')
    result = []
    for name, row in sorted(wanted.items()):
        p = folder / name
        st = p.lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_uid == owner and st.st_nlink == 1
                and not st.st_mode & 0o022 and st.st_size == row['bytes'], 'STAGE_FILE')
        require(digest(p) == row['sha256'], 'STAGE_HASH')
        result.append(str(p))
    return result


def check_preinstall(raw, paths):
    """APT Pre-Install-Pkgs protocol v1: exactly the approved archive paths."""
    lines = raw.splitlines()
    require(len(lines) == len(paths) and len(set(lines)) == len(lines)
            and set(lines) == set(paths), 'PREINSTALL_SET')
    return len(lines)


def check_notice_binding(raw, approved_digest, rows):
    """Require future reviewed receipt's exact bytes and all package identities."""
    require(re.fullmatch(r'[0-9a-f]{64}', approved_digest) and len(raw) <= 2*1024**2
            and hashlib.sha256(raw).hexdigest() == approved_digest, 'NOTICE_BINDING')
    v = json.loads(raw)
    require(v['status'] == 'PASS_PRIVATE_INTERNAL_DEVELOPMENT_ONLY', 'NOTICE_DISPOSITION')
    expected = {r['package']:r['sha256'] for r in rows}
    require(v['package_hashes'] == expected, 'NOTICE_PACKAGE_SET')
    return True


STAGE = Path("/var/tmp/pilotodin-wsl-native-install-file-only-20261201")
OLD_STAGE = Path("/var/tmp/pilotodin-wsl-native-install-20261201")
NOTICE_BLOB = "520924282ecf3bba8c32bc4fe07bb9922a3a5d46"
EXT_HASH = "20390f8a6f3b1e4d7cb45dd8652dabb259bbef688cbad839bcdb0b9ba7252f79"
QUERY = ["/usr/bin/dpkg-query","-W","-f=${binary:Package}\\t${db:Status-Status}\\t${Version}\\t${Architecture}\\n"]
def emit(**fields):
    print(json.dumps(dict(operation=OP,acceptance_credit=0,**fields),sort_keys=True),flush=True)

def scope():
    need("microsoft-standard-wsl2" in platform.release().lower() and platform.machine()=="x86_64","WSL_SCOPE")
    need(re.search(r'^VERSION_ID="?24\.04"?$',Path("/etc/os-release").read_text(),re.M),"NOBLE_SCOPE")
    verify_rows(ROWS)

def inv():
    return inventory(run(QUERY))

def raw_inventory_digest():
    return hashlib.sha256("\n".join(sorted(run(QUERY).splitlines())).encode()).hexdigest()

def owner_dir(path, uid):
    s=path.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid==uid and not s.st_mode&0o077,"SOURCE_DIR_CUSTODY")
    return path

def owner_paths(uid):
    home=Path(pwd.getpwuid(uid).pw_dir)
    need(home.resolve()==home and re.fullmatch(r"/home/[A-Za-z0-9_.-]+",str(home)),"HOME_SCOPE")
    base=owner_dir(home/"PilotODIN-DevBridge-v2",uid)
    old=owner_dir(owner_dir(base/"native-archives-20261201",uid)/"debs",uid)
    new=owner_dir(owner_dir(base/"native-recovery-v21-20261201",uid)/"debs",uid)
    return base,old,new

def write_json(path,data):
    with path.open("x",encoding="utf-8") as fp:
        json.dump(data,fp,sort_keys=True)
        fp.flush()
        os.fsync(fp.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def install_root():
    need(os.getuid()==0 and os.geteuid()==0 and os.environ.get("SUDO_UID","").isdigit(),"SCOPED_SUDO_REQUIRED")
    uid=int(os.environ["SUDO_UID"])
    need(uid>0,"OWNER_UID")
    scope()
    os.umask(0o077)
    base,old,new=owner_paths(uid)
    ext=Path("/usr/share/doc/gcc-14-base/copyright")
    need(ext.resolve()==ext and ext.is_file() and ext.stat().st_uid==0 and sha(ext)==EXT_HASH,"EXTERNAL_NOTICE_DRIFT")
    need(run(["/usr/bin/dpkg-query","-W","-f=${db:Status-Status}\\t${Version}","gcc-14-base"])=="installed\t14.2.0-4ubuntu2~24.04.1","EXTERNAL_VERSION_DRIFT")
    parent=STAGE.parent.lstat()
    need(stat.S_ISDIR(parent.st_mode) and parent.st_uid==0 and parent.st_mode&stat.S_ISVTX and STAGE.parent.resolve()==STAGE.parent,"ROOT_STAGE_PARENT")
    need(not STAGE.exists() and not STAGE.is_symlink(),"ATTEMPT_ALREADY_RESERVED")
    before=inv()
    expected_after(before,ROWS)
    old_stat=OLD_STAGE.lstat()
    need(stat.S_ISDIR(old_stat.st_mode) and old_stat.st_uid==0 and not old_stat.st_mode&0o022 and OLD_STAGE.resolve()==OLD_STAGE,"PRIOR_JOURNAL_CUSTODY")
    def old_json(name):
        p=OLD_STAGE/name
        st=p.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_nlink==1 and not st.st_mode&0o022 and st.st_size<=2*1024*1024,"PRIOR_JOURNAL_FILE")
        return json.loads(p.read_text())
    prior=old_json("reserved.json")
    need(prior["operation"]=="P4-WSL-V21-NATIVE-INSTALL-20261201" and prior["source_uid"]==uid and prior["notice_blob"]==NOTICE_BLOB,"PRIOR_BINDING")
    need(prior["baseline"]==[[n,a,v] for (n,a),v in sorted(before.items())],"PRIOR_BASELINE_DRIFT")
    need(old_json("apt-exit.json")=={"exit":100} and not (OLD_STAGE/"hook-passed.json").exists() and not (OLD_STAGE/"complete.json").exists(),"PRIOR_RESULT_DRIFT")
    need(not run(["/usr/bin/dpkg","--audit"]).strip(),"DIRTY_DPKG")
    STAGE.mkdir(mode=0o755)
    STAGE.chmod(0o755)
    write_json(STAGE/"reserved.json",{"operation":OP,"notice_blob":NOTICE_BLOB,"source_uid":uid,"baseline":[[n,a,v] for (n,a),v in sorted(before.items())]})
    debs=STAGE/"debs"
    debs.mkdir(mode=0o755)
    debs.chmod(0o755)
    for row in ROWS:
        name=row["filename"].rsplit("/",1)[1]
        copy_verified((old if row["package"] in RETAIN else new)/name,debs/name,row,uid)
    paths=verified_paths(debs,ROWS,0)
    empty=STAGE/"empty"
    empty.mkdir(mode=0o755)
    empty.chmod(0o755)
    blank=STAGE/"blank.conf"
    blank.write_text("",encoding="utf-8")
    blank.chmod(0o644)
    conf=STAGE/"apt.conf"
    conf.write_text(f'Dir::Etc::parts "{empty}";\nDir::Etc::main "{blank}";\n',encoding="utf-8")
    conf.chmod(0o644)
    env={**ENV,"APT_CONFIG":str(conf),"DEBIAN_FRONTEND":"noninteractive"}
    extra=["-o","Dir::Etc::sourcelist="+str(blank),"-o","Dir::Etc::sourceparts="+str(empty),"-o","Dir::State::lists="+str(empty),"-o","Dir::State::status=/var/lib/dpkg/status","-o","Dir::Cache::pkgcache=","-o","Dir::Cache::srcpkgcache=","-o","APT::Install-Suggests=false","-o","DPkg::Lock::Timeout=0"]
    # The only exposed APT transport is the installed root-owned local file method.
    method=Path("/usr/lib/apt/methods/file")
    need(method.resolve()==method and all(p.stat().st_uid==0 and not p.stat().st_mode&0o022 for p in (method,*method.parents)) and stat.S_ISREG(method.stat().st_mode) and os.access(method,os.X_OK),"FILE_METHOD_CUSTODY")
    methods=STAGE/"methods"
    methods.mkdir(mode=0o755)
    methods.chmod(0o755)
    (methods/"file").symlink_to(method)
    need(list(p.name for p in methods.iterdir())==["file"] and (methods/"file").resolve()==method,"FILE_ONLY_METHODS")
    extra+=["-o","Dir::Bin::Methods="+str(methods),"-o","Acquire::Retries=0"]
    common=["/usr/bin/apt-get","--no-remove","--no-install-recommends",*extra]
    sim=subprocess.run([*common,"-s","install",*paths],env=env,capture_output=True,text=True,timeout=120)
    write_json(STAGE/"simulation.json",{"exit":sim.returncode,"stdout":sim.stdout,"stderr":sim.stderr})
    need(sim.returncode==0,"PROTECTED_SIMULATION_FAILED")
    check_simulation(sim.stdout,ROWS)
    need(inv()==before,"BASELINE_DRIFT")
    # APT invokes this fixed root-owned hook before dpkg. It admits only the exact path set and baseline.
    hook=STAGE/"preinstall.py"
    marker=STAGE/"hook-passed.json"
    hook.write_text(
        "import hashlib,json,os,subprocess,sys\n"
        +"paths="+repr(paths)+"\n"
        +"query="+repr(QUERY)+"\n"
        +"baseline="+repr(raw_inventory_digest())+"\n"
        +"marker="+repr(str(marker))+"\n"
        +"raw=sys.stdin.read(65537)\n"
        +"lines=raw.splitlines()\n"
        +"print(json.dumps({'hook_input_bytes':len(raw),'hook_entries':len(lines),'hook_unique':len(set(lines)),'hook_exact':len(lines)==len(paths) and set(lines)==set(paths)}),flush=True)\n"
        +"if len(raw)>65536 or len(lines)!=len(paths) or len(set(lines))!=len(lines) or set(lines)!=set(paths): sys.exit(71)\n"
        +"out=subprocess.check_output(query,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'},text=True)\n"
        +"if hashlib.sha256('\\n'.join(sorted(out.splitlines())).encode()).hexdigest()!=baseline: sys.exit(72)\n"
        +"with open(marker,'x',encoding='utf-8') as fp:\n"
        +"    json.dump({'packages':len(lines),'baseline_match':True},fp); fp.flush(); os.fsync(fp.fileno())\n",
        encoding="utf-8")
    need(inv()==before,"BASELINE_DRIFT")
    write_json(STAGE/"issued.json",{"archive_count":60,"archive_bytes":91443642,"upgrades":3,"removals":0,"notice_blob":NOTICE_BLOB})
    print("Exact protected simulation passed; starting approved offline APT transaction.",flush=True)
    with (STAGE/"apt-install.log").open("xb") as log:
        proc=subprocess.run([*common,"-o","DPkg::Pre-Install-Pkgs::=/usr/bin/python3 -I -B "+str(hook),"-y","install",*paths],env=env,stdout=log,stderr=subprocess.STDOUT)
        log.flush()
        os.fsync(log.fileno())
    write_json(STAGE/"apt-exit.json",{"exit":proc.returncode})
    if proc.returncode!=0:
        # Only fixed diagnostic fields, never raw journal or package-manager logs.
        with (STAGE/"apt-install.log").open("rb") as log:
            log.seek(max(0,os.fstat(log.fileno()).st_size-65536))
            tail=log.read(65536).decode("utf-8","replace")
        hook_lines=[]
        for line in tail.splitlines():
            try: obj=json.loads(line)
            except ValueError: continue
            if isinstance(obj,dict) and set(obj)=={"hook_input_bytes","hook_entries","hook_unique","hook_exact"} and all(type(obj[k])==int for k in ("hook_input_bytes","hook_entries","hook_unique")) and type(obj["hook_exact"])==bool: hook_lines.append(obj)
        emit(status="APT_FAILED_JOURNAL_RETAINED",apt_exit=proc.returncode,hook_witness=hook_lines[-2:],hook_marker=marker.exists())
        raise GateError("APT_INSTALL_FAILED")
    need(marker.is_file() and json.loads(marker.read_text())=={"packages":60,"baseline_match":True},"PREINSTALL_HOOK_NOT_VERIFIED")
    after=inv()
    delta=check_delta(before,after,ROWS)
    need(not run(["/usr/bin/dpkg","--audit"]).strip(),"POSTINSTALL_DPKG_AUDIT")
    write_json(STAGE/"complete.json",{"status":"PASS","delta":delta,"after":[[n,a,v] for (n,a),v in sorted(after.items())]})
    emit(status="PACKAGE_TRANSACTION_PASS",installation="PERFORMED",packages=60,new_packages=57,upgrades=3,removals=0,other_installed_package_changes=0,protected_simulation="PASS",preinstall_hook="PASS",dpkg_audit="PASS")

def smoke():
    tools={"cc":"--version","c++":"--version","make":"--version","cmake":"--version","ninja":"--version","pkg-config":"--version","aclocal":"--version","autoreconf":"--version","libtoolize":"--version","nasm":"-v","zip":"-v","unzip":"-v","m4":"--version","bison":"--version","flex":"--version","gperf":"--version"}
    for name,arg in tools.items():
        path=Path("/usr/bin")/name
        need(path.is_file() and path.resolve().stat().st_uid==0,"TOOL_MISSING")
        run([str(path),arg],20)
    need(Path("/usr/share/aclocal/libtool.m4").is_file() and Path("/usr/share/aclocal/ax_check_compile_flag.m4").is_file(),"MACRO_MISSING")
    with tempfile.TemporaryDirectory(prefix="pilotodin-native-smoke-") as tmp:
        p=Path(tmp)
        for lang,compiler in (("c","cc"),("cpp","c++")):
            source=p/("check."+lang)
            target=p/("check-"+lang)
            source.write_text("int main(void){return 0;}\n",encoding="utf-8")
            run(["/usr/bin/"+compiler,str(source),"-o",str(target)],60)
            run([str(target)],10)
    emit(status="PASS",installation="PERFORMED",tool_probes=len(tools),macro_checks=2,compiler_smoke=2)

def main():
    scope()
    if os.getuid()==0:
        need(sys.argv[0]=="-" and sys.argv[1:]==["--approved-root-worker"],"ROOT_INVOCATION")
        install_root()
        return
    need(not sys.argv[1:] and os.environ.get("WSL_DISTRO_NAME")=="Ubuntu-24.04","WSL_SCOPE")
    base,old,new=owner_paths(os.getuid())
    lock=base/"stage.lock"
    owned(lock,2)
    with lock.open("rb") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
        need(not STAGE.exists() and not STAGE.is_symlink(),"ATTEMPT_ALREADY_RESERVED")
        source=Path(__file__).read_bytes()
        # The owner command verifies this Git blob and exact file before invoking. No root imports from checkout.
        print("Starting the one newly approved file-only Ubuntu-24.04 native toolchain transaction; sudo may request your password.",flush=True)
        p=subprocess.run(["/usr/bin/sudo","--","/usr/bin/python3","-I","-B","-u","-","--approved-root-worker"],input=source)
        need(p.returncode==0,"ROOT_WORKER_STOP")
        smoke()

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        emit(status="STOP",reason=str(exc) if isinstance(exc,GateError) and re.fullmatch("[A-Z0-9_]+",str(exc)) else type(exc).__name__,recovery="RECONCILE_PRIVATE_JOURNAL_NO_REPLAY")
        sys.exit(1)
