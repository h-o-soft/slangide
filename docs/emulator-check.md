# エミュレータでの確認手順（CSpect）

実 ROM（NextZXOS 2.10）のもとで IDE が動くかを、CSpect で確かめる手順。
SD の読み込み速度は、エミュレータでは測らない（実機で測る）。

## 使うもの

- 置き場は環境変数 `ZXN` で指す（`tools/emu/cspect.sh` は、無ければ止まる）。
- CSpect 4.5.1.0（mono で動かす）。`$ZXN/cspect`
  - `enNextZX.rom` と `enNxtmmc.rom` は、System/Next 26.11 から写したもの。
- SD イメージの写し `$ZXN/work/zxslang-sd.img`
  - 原本 `sn-26.11/cspect-next-1gb.img` には書き込まない。
  - `C:/SLANGIDE/` に NEX と試験用プログラムを置いてある。
- mtools（`$ZXN/mtools/bin`）で、イメージの中のファイルを読み書きする。
- 自分専用の画面 Xvfb `:55`。TCP は開かない。キーは xdotool で送り、画面は xwd で取り込む。
- 手順をまとめたスクリプト `tools/emu/cspect.sh`（`source` して使う）。

ZEsarUX は 26.11 を起動できなかった（menu.ini のエラー、hybrid は黒い画面のまま）。
遠隔操作の口が 127.0.0.1 に限れないこともあり、使っていない（消さずに残してある）。

## 手順

```sh
source tools/emu/cspect.sh
xvfb_start                                   # 一度だけ。動いていれば何もしない
put_nex build/test/sd/SLANGIDE/SLANGIDE.NEX  # CSpect を止めた状態で
cspect_start                                 # NextZXOS のメニューまで 15 秒待つ
launch_ide                                   # ブラウザ → C:/SLANGIDE → SLANGIDE.NEX
press r; wait_s 4; shot after_run 200        # $OUT/after_run.png
press q; wait_s 8
cspect_quit                                  # Escape で終える
sess_show                                    # SESS0/1.DAT の世代と状態
```

- **CSpect は Escape で終える。** プロセスを止めると、SD イメージへの書き込みが失われる。
- 止めるときは自分の PID だけを止める（`cspect_pid`）。名前で一括に止めない。
- ブラウザの並びは、ファイルが増えると変わる。`launch_ide` はイメージの中身から位置を数えている。
  - 決まった回数だけ下へ動かすと、思わぬファイルで Enter を押してしまう（名前の変更の画面が出た）。
- コマンド行に打ち込む方法は、キーの対応が合わず使えなかった。

## 試験用プログラム

`tests/harness.py` の `program(NAME)` で作り、`$STAGE`（`work/stage/SLANGIDE`）に置いてから
`run_case NAME.BIN TAG [break]` で走らせる。

## 確かめたこと（2026-11-07, NextZXOS 2.10 / core 3.03.00）

| 項目 | 結果 |
|---|---|
| ブラウザから NEX を起動し、デモの画面が出る | 動いた |
| F（部品の読み直し）、Q（NextZXOS のメニューへ戻る） | 動いた |
| END / STOP（SYSV の後） | `Last run: END` / `STOP`、`files closed 0` |
| LOOP + BREAK（CAPS SHIFT+SPACE を 1.5 秒） | `Last run: BREAK` |
| MESS（速度・Layer2・パレット・Copper などを変え、MMU0〜6 を付け替える） | `Last run: STOP`。80 桁の画面に戻る |
| FILES（2 つ開いたまま戻る） | `files closed 2`。U1.TMP と U2.TMP ができている |
| HANG → 電源を切る（Escape）→ 起動し直す | 復旧を尋ね、Y で `Restored.` |
| 戻った後のセッション記録（CLEAN）が SD に残る | 直したあとは残る（下記） |

### 見つけて直したこと

- **戻った後の書き込みが SD に残らなかった。**
  - 書き込み・F_SYNC・閉じる・読み戻しは、どれも成功していた。読み戻しはキャッシュから返っていたらしい。
  - 一つずつ外して確かめた。sysvars の書き戻し、K_HW_RESET、DMA の停止、終了前の DOS_FLUSH は、どれも関係なかった。
  - 原因は、戻るときに BANKM/BANK678 の値で 7FFD/1FFD を書き直していたことだった。書き直しをやめた（docs/memory-map.md）。
- **MESS が CSpect のデバッガで止まった。**
  - CSpect は、初期化していない Copper のメモリを Copper が実行すると、デバッガに入る（CSpectReadme.txt）。
  - 実機では起きないので、MESS は Copper に HALT を一つ書いてから動かすようにした。

## 実機コンパイラの確認（2026-11-07）

- `SOURCE.SL` をイメージの `C:/SLANGIDE/` に置き、デモで L、C を押す。
- 実機コンパイラで組んだプログラム（PRINT、FOR、再帰）が、ULA 画面に表示して END で戻った。コンパイルは 2 秒かからなかった。
- M で map を流して見られた。`SOURCE.MAP` もイメージに書かれていた。

## エディタと IDE の一巡の確認（2026-11-07）

- 起動するとエディタが出た。EXTEND L で `SOURCE.SL`（196 バイト、CR LF）を読み、EXTEND R でコンパイルして実行し、`Run ended: END` でエディタに戻った。
- EXTEND M で map の一覧が出た。2（名前順）、T、BREAK でエディタに戻った。
- **編集 → 実行 → 戻るを 20 回**: 毎回、下へ 1 行移り、空白を入れて DELETE で消し、EXTEND R。20 回とも `Run ended: END` で戻り、長さは 196 のまま、カーソルは前の位置のまま、変更の印 `*` も残った。続けて EXTEND S で `Saved 196 bytes.`。イメージから読み出した `SOURCE.SL` は元と同じで、`SOURCE.TMP` と `SOURCE.BAK` は残っていなかった。
- CSpect のキー: CAPS SHIFT は左 Shift、SYMBOL SHIFT は右 Ctrl。EXTEND は両方を押す。xdotool で送るときは、Shift を押してから文字を押し、離すのは文字が先（同時に送ると取りこぼす）。
- EXTEND Q（終了）: 数十秒の黒い画面のあと、`TBBLUE.TBU` だけが並んだブラウザが出た。終了はソフトリセット（初めから同じで、エディタを足す前の NEX でも同じだった）。

### 見つけて直したこと

- **CR LF のテキストで、上へ移るとカーソルが CR と LF の間に入った。** 実行から戻ると、表示の 1 行目が LF だけの空の行になっていたことで分かった。行頭を求める処理が、CR と LF の間の位置を行の始まりと見ていた。直して、試験（E1、E5）を足した。

## エミュレータでは確かめられないこと

- SD の読み込みの速さ（実機で測る）。
- 実機の BREAK キーの読め方（CSpect では CAPS SHIFT+SPACE として読めた）。
- 本物の SD カードでの、書き込みと電源断の関係。

## 言語の残りの確認（CSpect）

- `SOURCE.SL`（言語の残りの見本）と、それが `#INCLUDE` する `P4LIB.SL` を `C:/SLANGIDE/` に置き、エディタで EXTEND L、EXTEND R。
  - NextZXOS のファイル読み込みで `P4LIB.SL` を取り込み、期待した 5 行が ULA 画面に出て、`Run ended: END` でエディタに戻った。EXTEND V で同じ画面、EXTEND M の map に `F 8003 0002 SUM`（定義行は `#INCLUDE` の行）。
- `P4LIB.SL` の 6 行目を誤りにして同じことをすると、`P4LIB.SL Line 6: Expression expected`。キーで戻ると、カーソルは 2 行目（`#INCLUDE`）、最下行に `Errors: 1. First at line 2`。
