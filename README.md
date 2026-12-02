# Penjadwalan Ujian Berbasis Pewarnaan Graf: Greedy, Backtracking, dan Branch and Bound

Kode sumber dan eksperimen untuk artikel
**"Comparative Study of Greedy, Backtracking, and Branch and Bound Algorithms for University
Examination Timetabling Based on Graph Coloring"**
(*Studi Komparatif Algoritma Greedy, Backtracking, dan Branch and Bound pada Penjadwalan Ujian
Perguruan Tinggi Berbasis Pewarnaan Graf*).

Final Project mata kuliah **Desain dan Analisis Algoritma**, Program Studi Informatika, Fakultas
Teknologi Informasi dan Sains Data, Universitas Sebelas Maret.

| No | Nama | NIM |
|---|---|---|
| 1 | Eskiela Vatsabel Agatya | L0125010 |
| 2 | Nesya Saphira Ramadhani | L0125058 |
| 3 | Ayu Atikah Azhar | L0125127 |

- Repositori: `https://github.com/Eskiela-Vatsabel-Agatya/DAA-Project`
- Jurnal tujuan: **ITSmart: Jurnal Ilmiah Teknologi dan Informasi**, https://jurnal.uns.ac.id/itsmart

---

## 1. Permasalahan

Setiap ujian membutuhkan satu *slot* waktu. Dua ujian **bentrok** jika ada minimal satu mahasiswa
yang mengambil keduanya, sehingga keduanya tidak boleh berada di slot yang sama. Tujuannya adalah
**meminimalkan jumlah slot** (periode ujian sesingkat mungkin) dengan **nol bentrok**.

Masalah ini dimodelkan sebagai **pewarnaan graf**:

| Penjadwalan ujian | Graf |
|---|---|
| ujian / mata kuliah | simpul |
| dua ujian punya mahasiswa yang sama | sisi |
| slot waktu | warna |
| jadwal tanpa bentrok | pewarnaan yang sah (simpul bertetangga beda warna) |
| jumlah slot minimum | bilangan kromatik χ(G) |

Keluaran program berupa pengelompokan "Slot 1: …, Slot 2: …". Pemetaan slot ke tanggal/jam
nyata, ruang, kapasitas ruang, pengawas, dan batas "maksimal N ujian per hari" berada di luar
cakupan (lihat saran pada makalah). Opsi `--start-date` hanya memetakan slot ke tanggal hari kerja
secara sederhana.

### Contoh mainan (data/sample/toy.csv)

| Mahasiswa | Mata kuliah |
|---|---|
| Ani | ALG, BD |
| Budi | BD, KAL |
| Cici | KAL, FIS |
| Dedi | ALG, WEB |
| Eka | WEB, FIS |

Graf konfliknya adalah siklus ALG–BD–KAL–FIS–WEB–ALG (siklus ganjil C5), sehingga 2 slot tidak
cukup dan **χ(G) = 3**: Slot 1 = {ALG, KAL}, Slot 2 = {BD, FIS}, Slot 3 = {WEB}
(gambar: `figures/fig_toy_graph.png`).

## 2. Algoritma

Semua algoritma memakai graf konflik yang sama dan mengembalikan rekaman hasil yang sama
(`timetabling/metrics.py`). Setiap pewarnaan diperiksa dengan `is_proper_coloring()`.

| Metode | File | Ide | Kompleksitas waktu |
|---|---|---|---|
| Brute force (*exhaustive search*) | `timetabling/brute_force.py` | Untuk m = 1, 2, …: coba semua mⁿ penugasan, ambil yang pertama tanpa bentrok. Hanya untuk n ≤ 10. | O(mⁿ·\|E\|) |
| Greedy Welsh–Powell | `timetabling/greedy.py` | Urutkan simpul dari derajat terbesar; tiap simpul diberi slot terkecil yang belum dipakai tetangganya (*first-fit*). Keputusan tidak pernah dibatalkan. | O(n log n + \|E\|) dengan himpunan ketetanggaan (O(n²) dengan matriks) |
| Greedy urutan asli | `timetabling/greedy.py` | Aturan *first-fit* yang sama, urutan sesuai input. Menunjukkan bahwa greedy sensitif terhadap urutan. | sama |
| Backtracking (runut-balik) | `timetabling/backtracking.py` | Prosedur `PewarnaanGraf(k)` + `WarnaBerikutnya(k)` dari slide kuliah (versi keputusan m-warna), dijalankan untuk m = LB, LB+1, …, UB−1. | O(n·mⁿ) (slide) |
| Branch and Bound (*least-cost search*) | `timetabling/branch_and_bound.py` | B&B = BFS + *least cost search*: antrian prioritas Q berisi simpul hidup; simpul dengan nilai taksiran ĉ terkecil menjadi simpul-E. | eksponensial (kasus terburuk) |

**Batas bawah (LB)** = ukuran klik yang ditemukan secara heuristik (`greedy_clique`): sebuah klik
berukuran q butuh q warna berbeda, jadi LB ≤ χ(G) selalu sah, tetapi belum tentu ketat.
**Batas atas (UB)** = hasil greedy Welsh–Powell.

### Backtracking
Mengikuti slide *Algoritma Runut-balik* (pewarnaan graf): `x[k] ← (x[k]+1) mod (m+1)`, periksa
`GRAF[k,j]` dan `x[k] = x[j]`, mundur ketika `x[k] = 0`. Perbedaan yang disengaja (didokumentasikan
di docstring): berhenti pada solusi pertama (slide mencetak semua solusi), hanya memeriksa entri
`GRAF[k,·]` yang bernilai *true* (hasil sama), urutan simpul = urutan Welsh–Powell
(`--order natural` untuk urutan input), dan nilai m dinaikkan dari LB sampai UB−1. m pertama yang
berhasil adalah χ(G); jika tidak ada, hasil greedy terbukti optimal.

### Branch and Bound (least-cost search)
Mengikuti *Algoritma Global Branch & Bound* pada slide kuliah:
1. Masukkan simpul akar ke antrian Q.
2. Jika Q kosong, berhenti.
3. Ambil dari Q simpul i dengan **nilai taksiran ĉ(i) terkecil** → simpul-E.
4. Jika i simpul solusi (semua ujian sudah diberi slot), solusi optimal ditemukan, berhenti.
   Jika bukan, bangkitkan semua anaknya.
5. Hitung ĉ untuk setiap anak dan masukkan ke Q; kembali ke langkah 2.

Rancangan untuk pewarnaan graf:
- **Pohon ruang status**: aras ke-i memberi slot pada simpul ke-i (urutan Welsh–Powell).
- **Pemecahan simetri**: anak boleh memakai slot yang sudah dipakai (tanpa bentrok) atau tepat satu
  slot **baru**, sehingga jadwal yang hanya berbeda penamaan slot tidak dibangkitkan dua kali.
- **Nilai taksiran** ĉ(simpul) = max(jumlah slot yang sudah dipakai, LB). Nilai ini tidak pernah
  melebihi jumlah slot akhir penyelesaian mana pun, sehingga simpul solusi pertama yang diambil dari
  Q pasti optimal.
- **Prioritas**: (ĉ, −kedalaman, urutan masuk): ĉ terkecil dulu; jika sama, simpul yang lebih dalam.
- **Batas (bound)**: UB = hasil greedy. Anak dengan ĉ ≥ UB tidak dimasukkan ke Q (dibunuh, dihitung
  sebagai `pruned`). Simpul hidup yang ĉ-nya ≥ UB ketika diambil juga dibunuh (seperti contoh TSP di
  slide).
- **Berhenti**: UB = LB sejak awal (greedy sudah terbukti optimal), simpul solusi diambil dari Q,
  atau Q kosong (solusi terbaik yang ada terbukti optimal).
- **Pengaman**: batas waktu dan batas jumlah simpul hidup (2.000.000). Jika tercapai, solusi terbaik
  yang diketahui dikembalikan dengan `optimal_proven = False`.

Ini **bukan** DFS dengan pemangkasan (itu backtracking dengan fungsi pembatas).

## 3. Instalasi

Python 3.10+ (diuji dengan Python 3.12 di Windows 11).

```bash
pip install -r requirements.txt
```

## 4. Cara pakai

Semua perintah dijalankan dari folder repositori ini.

```bash
# Satu algoritma → jadwal (brute | greedy | greedy-natural | backtracking | bnb)
python main.py solve --input data/sample/toy.csv --algo bnb
python main.py solve --input data/sample/toy.csv --algo greedy --output schedule.csv
python main.py solve --input data/sample/toy.csv --algo backtracking --order natural --timeout 30

# Opsional: petakan slot ke tanggal hari kerja (Sabtu/Minggu dilewati)
python main.py solve --input data/sample/toy.csv --algo bnb --start-date 2026-12-07 --slot-times "08:00,13:00"

# Contoh kelemahan greedy: urutan 1,4,2,3 memakai 3 slot, optimum 2
python main.py solve --input data/sample/path4.csv --greedy-order 1,4,2,3
python main.py compare --input data/sample/path4.csv

# Bandingkan semua algoritma dalam satu tabel
python main.py compare --input data/sample/toy.csv
python main.py compare --input data/sample/toy.csv --algos greedy,bnb --timeout 10

# Benchmark Toronto (awalan nama file tanpa .crs/.stu)
python main.py solve --toronto data/toronto/hec-s-92 --algo bnb --timeout 60
python main.py stats --toronto data/toronto/sta-f-83
```

Contoh keluaran `compare` pada data mainan:

```
Algorithm              | Slots | Optimal? | Time (ms) | Nodes | Backtracks/Pruned | Timeout
-----------------------+-------+----------+-----------+-------+-------------------+--------
Brute force            |     3 |      yes |      0.09 |    66 |                 0 |      no
Greedy (Welsh-Powell)  |     3 |        - |      0.05 |     5 |                 0 |      no
Greedy (natural order) |     3 |        - |      0.02 |     5 |                 0 |      no
Backtracking           |     3 |      yes |      0.22 |     8 |                 9 |      no
Branch and Bound (LC)  |     3 |      yes |      0.19 |     5 |                 3 |      no
```
(Waktu bergantung pada mesin.)

### Format input
- **CSV pendaftaran**: satu baris per pendaftaran, `student_id,course_code` (baris judul opsional).
- **Toronto**: `<nama>.crs` (`id_ujian jumlah_mahasiswa`) dan `<nama>.stu` (satu baris per
  mahasiswa, id ujian dipisah spasi). Baris kosong diabaikan, id ganda dalam satu baris dihitung
  sekali, sisi diduplikasi.

### Data sintetis
```bash
python generator/generate_enrollment.py --courses 50 --students 250 \
    --min-per-student 3 --max-per-student 6 --seed 5001 --out data/synthetic/contoh.csv
```
Parameter disimpan di file `.json` pendamping. Data sintetis bersifat **buatan** (bukan data UNS).

## 5. Reproduksi eksperimen

```bash
python -m pytest -q                              # semua uji
python experiments/run_experiments.py            # E0–E3, 4 proses paralel (± 32 menit di mesin uji)
python experiments/make_figures.py               # figures/*.png dari results/*.csv
python experiments/summarize.py                  # results/RESULTS_SUMMARY.md dari CSV
```

Opsi: `--only e0,e2`, `--workers N`, `--seeds N`, `--timeout S`, `--toronto-timeout S`,
`--sizes 10,20,30`, `--settings default,low`, `--quick` (uji cepat ke `results_quick/`).

| Eksperimen | Isi | Keluaran |
|---|---|---|
| E0 | kebenaran: data mainan, lintasan 4 simpul, brute force = backtracking = B&B pada 36 graf acak kecil | `results/e0_correctness.csv` |
| E1 | skala pada data sintetis, n ∈ {10, …, 200}, 2 tingkat kepadatan, 5 seed, batas waktu 60 s | `results/e1_synthetic.csv`, `results/e1_synthetic_agg.csv` |
| E2 | benchmark Toronto/Carter (6 instans eksak dengan batas 300 s, 6 instans besar hanya greedy + LB) | `results/e2_toronto.csv`, `results/e2_toronto_runs.csv` |
| E3 | sensitivitas urutan greedy (100 urutan acak, n = 50) | `results/e3_greedy_orders*.csv` |

Lingkungan uji dicatat di `results/environment.txt`; ringkasan angka dan temuan ada di
`results/RESULTS_SUMMARY.md`.

## 6. Sumber data

1. **Data sintetis** dari `generator/generate_enrollment.py` (seed tetap, dapat direproduksi).
2. **Benchmark Toronto/Carter** (data pendaftaran nyata yang dianonimkan dari beberapa universitas):
   M. W. Carter, G. Laporte, and S. Y. Lee, "Examination timetabling: Algorithmic strategies and
   applications," *Journal of the Operational Research Society*, vol. 47, no. 3, pp. 373–383, 1996.
   Diunduh dari laman data Rong Qu, University of Nottingham
   (https://people.cs.nott.ac.uk/pszrq/data.htm), lihat `data/toronto/SOURCE.txt`.
   Rujukan pendamping: R. Qu, E. K. Burke, B. McCollum, L. T. G. Merlot, and S. Y. Lee, "A survey
   of search methodologies and automated system development for examination timetabling,"
   *Journal of Scheduling*, vol. 12, no. 1, pp. 55–89, 2009.

Greedy Welsh–Powell: D. J. A. Welsh and M. B. Powell, "An upper bound for the chromatic number of a
graph and its application to timetabling problems," *The Computer Journal*, vol. 10, no. 1,
pp. 85–86, 1967.


## 7. Struktur repositori

```text
Examination-Timetabling/
├── main.py                      # CLI (solve / compare / stats)
├── README.md                    # Dokumentasi proyek
├── requirements.txt             # Dependensi Python
├── .gitignore
├── .gitattributes
│
├── timetabling/                 # Graf konflik, validasi, dan algoritma
│   ├── graph.py
│   ├── validate.py
│   ├── greedy.py
│   ├── backtracking.py
│   ├── branch_and_bound.py
│   ├── brute_force.py
│   ├── io.py
│   └── metrics.py
│
├── generator/                   # Pembangkit data pendaftaran sintetis
│   └── generate_enrollment.py
│
├── experiments/                 # Eksperimen dan visualisasi hasil
│   ├── run_experiments.py
│   ├── make_figures.py
│   └── summarize.py
│
├── data/
│   ├── sample/                  # Dataset contoh
│   │   ├── README.md
│   │   ├── toy.csv
│   │   ├── toy_courses.csv
│   │   └── path4.csv
│   ├── synthetic/               # Data sintetis (dibangkitkan ulang)
│   │   └── README.md
│   └── toronto/                 # Benchmark Toronto dan SOURCE.txt
│
├── results/                     # CSV hasil eksperimen dan ringkasan
│   ├── e2_colorings/             # Hasil pewarnaan algoritma (.json)
│   ├── RESULTS_SUMMARY.md
│   ├── summary_notes.md
│   ├── environment.txt
│   └── run_log.txt
│
├── figures/                     # Visualisasi hasil eksperimen (PNG 300 dpi)
│   └── fig_*.png
│
├── tests/                       # Pengujian menggunakan pytest
│   └── test_timetabling.py
│
└── File_Projek/                  # Dokumen proyek
    ├── Kelompok 8_PPT Projek.pdf
    └── Kelompok 8_Paper Projek.pdf
```


## 8. Status untuk Fase 2 (makalah)

Fase 2 dan 3 **hanya** mengambil angka dari file berikut:
- `results/RESULTS_SUMMARY.md` (ringkasan, tabel, temuan, keterbatasan)
- `results/e0_correctness.csv`, `results/e1_synthetic.csv`, `results/e1_synthetic_agg.csv`,
  `results/e2_toronto.csv`, `results/e2_toronto_runs.csv`, `results/e3_greedy_orders.csv`,
  `results/e3_greedy_orders_ref.csv`, `results/environment.txt`
- `figures/fig_runtime_vs_n.png`, `fig_slots_vs_n.png`, `fig_nodes_vs_n.png`, `fig_gap_greedy.png`,
  `fig_toy_graph.png`, `fig_toronto_bar.png`, `fig_flowchart.png` (+ `fig_flowchart.mmd`),
  `fig_greedy_orders.png`

### Catatan perubahan (CHANGELOG)
- 2026-11-27, Fase 1: implementasi lima metode, CLI, generator, eksperimen E0–E3, gambar, demo
  (B&B dibangun ulang sebagai *least-cost search*; demo walkthrough dan backtracking disalin tanpa
  perubahan), dan pytest.
- 2026-12-02: semua demo HTML (`demo/`) dan `experiments/build_demo.py` dihapus dari repositori ini;
  visualisasi interaktif sekarang hanya ada di repositori DAA-Project-All. Kode algoritma dan hasil
  eksperimen tidak diubah.
