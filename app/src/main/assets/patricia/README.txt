Patricia 5.1 (c) Adam Kulju - https://github.com/Adam-Kulju/Patricia
Dipakai dengan lisensi aslinya (lihat LICENSE). Engine di folder ini dikompilasi dari kode sumber Patricia asli
(commit 8a19bab) ke WebAssembly memakai engine-build/build_patricia.py. Perubahan hanya teknis:
net NNUE dimuat saat runtime, tanpa thread (pencarian berjalan di dalam worker), tanpa Syzygy.
Hasil pencarian diuji identik (jumlah node, langkah, skor) dengan build native dari kode asli.
