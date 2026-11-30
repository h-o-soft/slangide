# エミュレータでの確認手順（CSpect）

実 ROM（NextZXOS 2.10）環境下で IDE が正常に動作するかを CSpect で確認する手順である。
SD カードの読み込み速度はエミュレータでは計測しない（実機で計測する）。

## 使用ツールと環境

- 配置場所は環境変数 `ZXN` で指定する（未設定の場合、`tools/emu/cspect.sh` はエラー終了する）。
- CSpect 4.5.1.0（mono 上で実行）: `$ZXN/cspect`
  - `enNextZX.rom` と `enNxtmmc.rom` は System/Next 26.11 からコピーしたものを使用する。
- SD イメージの作業用コピー: `$ZXN/work/zxslang-sd.img`
  - 原本 `sn-26.11/cspect-next-1gb.img` には直接書き込まない。
  - `C:/SLANGIDE/` に NEX ファイルとテスト用プログラムを配置する。
- mtools（`$ZXN/mtools/bin`）: SD イメージ内のファイルを読み書きする。
- 専用仮想ディスプレイ Xvfb `:55`: TCP ポートは開かない。キー入力は `xdotool` で送信し、画面キャプチャは `xwd` で取得する。
- ヘルパースクリプト: `tools/emu/cspect.sh`（`source` で読み込んで使用する）。

なお、ZEsarUX は System/Next 26.11 を起動できなかった（`menu.ini` エラーおよび hybrid モードでのブラックアウト）。リモート制御ポートを `127.0.0.1` に限定できない点もあり、現在は使用していない（環境自体は削除せず残してある）。

## 実行手順

```sh
source tools/emu/cspect.sh
xvfb_start                                   # 初回のみ。起動済みなら何もしない
put_nex build/test/sd/SLANGIDE/SLANGIDE.NEX  # CSpect 停止中に実行する
cspect_start                                 # NextZXOS のメニュー表示まで 15 秒待機する
launch_ide                                   # ブラウザ → C:/SLANGIDE → SLANGIDE.NEX
press r; wait_s 4; shot after_run 200        # $OUT/after_run.png を取得
press q; wait_s 8
cspect_quit                                  # Escape キーで終了する
sess_show                                    # SESS0/1.DAT の世代と状態を確認する
```

- **CSpect は必ず Escape キーで終了する。** プロセスを強制終了すると、SD イメージへの書き込み内容が失われる。
- プロセスを終了する際は、自分の PID（`cspect_pid`）のみを対象とし、プロセス名での一括終了は行わない。
- ブラウザの一覧順序はファイル数が増減すると変化する。`launch_ide` はイメージ内のファイル一覧から対象位置を算出している。
  - 固定回数だけ下カーソルを送ると、意図しないファイル上で Enter を押してしまう（リネーム画面が開いた事例がある）。
- コマンドラインからの直接入力はキーマップが合わず使用できなかった。

## テスト用プログラム

`tests/harness.py` の `program(NAME)` で生成して `$STAGE`（`work/stage/SLANGIDE`）に配置し、`run_case NAME.BIN TAG [break]` で実行する。

## 確認結果（2026-11-07, NextZXOS 2.10 / core 3.03.00）

| 項目 | 結果 |
|---|---|
| ブラウザから NEX を起動し、デモ画面が表示される | 動作を確認 |
| F（コンポーネント再読み込み）、Q（NextZXOS メニューへ戻る） | 動作を確認 |
| END / STOP（SYSV 実行後） | `Last run: END` / `STOP`、`files closed 0` |
| LOOP + BREAK（CAPS SHIFT + SPACE を 1.5 秒長押し） | `Last run: BREAK` |
| MESS（CPU 速度・Layer 2・パレット・Copper 等を変更し、MMU0〜6 のマッピングを切り替え） | `Last run: STOP`。80 桁テキスト画面に復帰 |
| FILES（2 ファイルを開いたまま復帰） | `files closed 2`。`U1.TMP` と `U2.TMP` が生成されている |
| HANG → 電源断（Escape）→ 再起動 | 復旧確認プロンプトが表示され、Y で `Restored.` |
| 復帰後のセッション記録（CLEAN）が SD に永続化される | 修正後に永続化を確認（下記参照） |

### 発見した問題と修正内容

- **復帰後のファイル書き込みが SD イメージに残らなかった。**
  - 書き込み・`F_SYNC`・クローズ・読み戻しはいずれも成功していたが、読み戻しはキャッシュから返っていたとみられる。
  - sysvars の書き戻し、`K_HW_RESET`、DMA 停止、終了前の `DOS_FLUSH` を 1 つずつ外して切り分けたが、いずれも無関係だった。
  - 原因は、復帰時に `BANKM` / `BANK678` の値でポート `7FFD` / `1FFD` を再設定していたことであり、再設定をやめることで解決した（`docs/memory-map.md`）。
- **MESS 実行時に CSpect のデバッガが起動して停止した。**
  - CSpect では、未初期化の Copper メモリを Copper が実行するとデバッガに入る仕様がある（`CSpectReadme.txt`）。
  - 実機では発生しない現象だが、MESS 側で Copper に `HALT` 命令を 1 つ書き込んでから動作させるよう修正した。

## 実機コンパイラの確認（2026-11-07）

- `SOURCE.SL` をイメージの `C:/SLANGIDE/` に配置し、デモコンポーネントで L、C を押下した。
- 実機コンパイラでコンパイルしたプログラム（`PRINT`、`FOR`、再帰呼び出し）が ULA 画面に表示され、`END` で復帰した。コンパイル所要時間は 2 秒未満だった。
- M キーでシンボルマップをスクロール閲覧でき、`SOURCE.MAP` もイメージへ書き込まれていた。

## エディタと IDE の一連の動作確認（2026-11-07）

- 起動するとエディタ画面が表示された。`EXTEND L` で `SOURCE.SL`（196 バイト、CR LF）を読み込み、`EXTEND R` でコンパイル・実行後、`Run ended: END` でエディタに復帰した。
- `EXTEND M` でマップ一覧が表示され、`2`（名前順ソート）、`T`、`BREAK` でエディタに復帰した。
- **編集 → 実行 → 復帰を 20 回連続実行**: 毎回 1 行下へ移動してスペースを入力し、DELETE で削除してから `EXTEND R` を実行した。20 回すべて `Run ended: END` で復帰し、テキスト長は 196 バイトのまま、カーソル位置および変更フラグ `*` も保持された。続けて `EXTEND S` で `Saved 196 bytes.` が表示され、イメージから取り出した `SOURCE.SL` は元データと一致し、`SOURCE.TMP` や `SOURCE.BAK` も残存していなかった。
- CSpect のキー対応: CAPS SHIFT は左 Shift、SYMBOL SHIFT は右 Ctrl、`EXTEND` は両キー同時押しである。`xdotool` で送信する際は Shift を押してから文字キーを押し、離す際は文字キーを先に離す必要がある（同時送信すると入力を取りこぼす）。
- `EXTEND Q`（終了）: 数十秒の黒画面のあと、`TBBLUE.TBU` のみが並んだブラウザ画面が表示された。終了処理はソフトリセットであり、エディタ追加前の NEX と同じ挙動である。

### 発見した問題と修正内容

- **CR LF 改行のテキストで上移動すると、カーソルが CR と LF の間に入った。**
  - 実行から復帰した際、表示の 1 行目が LF のみの空行になったことから発覚した。行頭検索処理が CR と LF の間の位置を行頭と誤認していたため修正し、対応するテストケースを追加した。

## エミュレータでは確認できない項目

- SD カードの読み込み速度（実機で計測する必要がある）。
- 実機における BREAK キーの読み取り挙動（CSpect では CAPS SHIFT + SPACE として読み取れた）。
- 実物の SD カードにおける書き込みと電源断時の挙動。

## 追加言語機能（`#INCLUDE` 等）の確認（CSpect）

- 追加言語機能のサンプル `SOURCE.SL` と、そこから `#INCLUDE` される `P4LIB.SL` を `C:/SLANGIDE/` に配置し、エディタから `EXTEND L`、`EXTEND R` を実行した。
  - NextZXOS のファイル読み込み経由で `P4LIB.SL` を取り込み、期待どおりの 5 行が ULA 画面に出力され、`Run ended: END` でエディタに復帰した。`EXTEND V` で同一画面を再表示でき、`EXTEND M` のマップに `F 8003 0002 SUM`（定義行は `#INCLUDE` 行）が出力された。
- `P4LIB.SL` の 6 行目に構文エラーを入れて同様に実行すると、`P4LIB.SL Line 6: Expression expected` が表示された。キー押下で戻ると、カーソルは 2 行目（`#INCLUDE` 行）へ移動し、最下行に `Errors: 1. First at line 2` が表示された。
