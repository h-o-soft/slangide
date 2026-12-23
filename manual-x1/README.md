# SLANG IDE X1 版

SLANG IDE X1 版のユーザーマニュアルです。エディタ・コンパイラ・ファイラーの基本操作は Next 版と共通のため、ここでは X1 版固有の仕様と操作を説明します。共通の操作方法は Next 版マニュアル（`manual/user-guide.md`）を参照してください。

X1 版では、実機上の IDE 内で SLANG プログラムを編集・コンパイルし、LSX-Dodgers の COM プログラムとして即時実行および COM ファイル書き出しが行えます。

エディタを持たないコマンドライン版のコンパイラ `SLANG.COM` も同梱しています。純正の 320KB の EMM とフロッピーだけの X1 でも動作します（後述「コマンドライン版（`SLANG.COM`）」）。

## 動作要件

- **X1turbo**（turboZ を含む）。X1turbo 以外の X1 でも起動しますが動作保証外です。
- **LSX-Dodgers 1.62c 以降**（配布の VHD・D88 は 1.64）。IDE は LSX-Dodgers 内部の固定アドレスや内部挙動に依存しています（1.62c・1.63・1.64 ではその位置が共通であることを確認しています。他の DOS では動作しません）。
  - 起動時に LSX-Dodgers のバージョンと内部の作業領域の位置を確認し、X1 用の 1.62 以降でない場合や、作業領域の位置が異なる場合は `SLANGIDE: needs LSX-Dodgers 1.62c or later for the X1.` と表示して何も変更せず LSX-Dodgers に戻ります。
  - LSX-Dodgers から取得できるバージョン情報は「1.62」「1.63」のような形で、1.62c かどうかといった細かな差異は判別できません。1.62 系を使う場合は必ず 1.62c を使用してください。
- **EMM（外付け RAM ボード）512KB、または HDD**。IDE はエディタ・コンパイラ・ライブラリ・テキストを格納する「作業領域」を必要とします。
  - EMM がある場合は EMM を作業領域として使用します（最も高速な構成です）。426KB 以上が必要です（512KB の EMM なら足ります）。
  - EMM がない場合、または EMM が小さい場合（純正の 320KB など）は、**IDE を HDD 上に配置すれば** HDD 上のスワップファイルを作業領域として動作します（後述「EMM のない X1 での運用（HDD モード）」）。LSX-Dodgers に HDD ドライバ（LD-hdd）が必要です。
  - EMM も HDD もない（FD のみの）X1、および小さい EMM と FD だけの X1 では動作しません（`SLANGIDE: the EMM is too small (426KB or more needed),` と、次の行に `and the IDE's folder is not on a hard disk (LD-hdd).`）。EMM が 312KB 以上（純正の 320KB など）あれば、コマンドライン版 `SLANG.COM` は動作します（後述「コマンドライン版（`SLANG.COM`）」）。
- FD または HDD（EMM がある場合）。

X1turbo では EMM の読み書きに DMA を使用します（起動時に自動判定し、使用できない場合は CPU 転送へ自動的に切り替わります。特別な設定は不要です）。

## 配布 ZIP の構成（4 種類の形式）

X1 版の配布 ZIP（`SLANGIDE-X1-<バージョン>.zip`）には、IDE とコマンドライン版を 4 種類の形式で収録しています。環境に合わせていずれか 1 つを使用してください。

| 形式 | 内容 | おすすめの用途 |
|---|---|---|
| `SLANGIDE.VHD` | LSX-Dodgers 1.64 が起動する 32MB HDD イメージ。`\SLANGIDE` に IDE・コマンドライン版・ライブラリ（`.LIB`）・全サンプルを収録 | HDD 搭載 X1、HDD 対応エミュレータ |
| `SLANGIDE.D88` | LSX-Dodgers 1.64 の起動ディスク（2D）。LSX コマンドは必要最小限。`\SLANGIDE` に IDE・ライブラリ・一部サンプルを収録 | FD + EMM（426KB 以上）の X1 で IDE を使う場合、エミュレータ |
| `SLANG.D88` | LSX-Dodgers 1.64 の起動ディスク（2D）。LSX コマンドは `SLANGIDE.D88` と同じ。`\SLANGIDE` にコマンドライン版・ライブラリ・ほぼ全サンプルを収録（IDE は入っていません） | FD + 320KB の EMM の X1（後述「コマンドライン版（`SLANG.COM`）」） |
| `SLANGIDE` フォルダ | `SLANGIDE.COM`・`SLANGIDE.DAT`・`SLANG.COM`・`SLANG.DAT`・ライブラリ・全サンプルの個別ファイル群 | 手持ちの LSX-Dodgers 1.63 以降のディスクへ配置する場合（1.62c では VHD か D88 を推奨。後述「配置と起動」） |

- VHD および D88 に収録している LSX-Dodgers は 1.64 です（[tablacus/LSX-Dodgers](https://github.com/tablacus/LSX-Dodgers)、MIT ライセンス。ZIP 内の `LICENSE-LSX-Dodgers.txt`）。
- **VHD**: X1 またはエミュレータの HDD として起動すると LSX-Dodgers が立ち上がります。HDD ドライブ（LD-hdd では `H:`）へ移動し、`CD \SLANGIDE`、`SLANGIDE` と入力します。EMM がなくても HDD モードで動作します（後述「EMM のない X1 での運用（HDD モード）」）。
- **D88**: FD に書き出すかエミュレータへマウントして起動すると LSX-Dodgers が立ち上がります。`CD \SLANGIDE`、`SLANGIDE` と入力します。FD のみでは作業領域を確保できないため EMM が必須です。
  - 2D ディスクの容量制限により、サンプルは一部（`MANDEL.SL`・`FURUI.SL`・`FMANDEL.SL`・`LINE.SL`・`SCREEN.SL`・`SOUND.SL`・`INPUT.SL`・`MAGICSMP.SL`・`STARS_X1.SL`・`SPRTEST.SL`・`MUSIC.SL`、および `MUSIC.SL` が読み込む `PSGAKM.BIN`・`BGM.AKM`・`SE.AKX`・`ARKOS.TXT`）のみ収録しています。その他のサンプルは VHD または `SLANGIDE` フォルダから使用してください。
  - 空き容量を確保するため、LSX-Dodgers のコマンドは `HDD.COM`・`MODE.COM`・`SC.COM`・`EMM.COM`・`FORMAT.COM`・`FAKEFREE.COM` のみに絞っています（その他のコマンドは VHD のルートまたは LSX-Dodgers 配布ディスクにあります）。ディスクの空き容量は約 35KB です。
  - **自作プログラムは、ドライブ 1 に空のディスクを入れてそちらに保存することをおすすめします**（例：`B:` のルート）。`ESC L` のファイラーから別ドライブのファイルを開け、保存や `ESC W` の COM 出力も開いているファイルのドライブ・フォルダへ行われます。`#INCLUDE` で `.LIB` を使う場合は、使用する `.LIB` も同じフォルダへコピーしてください（`#INCLUDE` は編集中のファイルと同じフォルダから読み込みます）。
- **`SLANG.D88`**: コマンドライン版のための起動ディスクです。使い方は後述「コマンドライン版（`SLANG.COM`）」を参照してください。
  - 2D ディスクの容量制限と、コンパイルした COM を書き込む空き（32KB 以上）を残すため、大きなサンプル `CHIPTEST.SL`・`TILETEST.SL`・`TILSPR.SL` は収録していません。これらは VHD または `SLANGIDE` フォルダから使用してください。
- **`SLANGIDE` フォルダ**: 下の「配置と起動」の手順で自分のディスクに配置します。

## 配置と起動

- **個別ファイル（`SLANGIDE` フォルダ）を自分のディスクへ配置する場合は、LSX-Dodgers 1.63 以降を使用してください**（FD・HDD および EMM の有無を問いません）。1.62c にはディレクトリが 1 クラスタ分埋まった際の拡張処理に不具合があり、`SLANGIDE` フォルダの中身をコピーする際（ディスクによっては 31 ファイル目以降）や IDE 初回起動時に問題が発生することがあります（後述「つまずきやすい所」および「EMM のない X1 での運用（HDD モード）」）。**1.62c 環境では配布の VHD または D88 を使用してください**（中の `\SLANGIDE` ディレクトリはあらかじめ拡張済みです）。

1. ディスクに `\SLANGIDE` フォルダを作成し、ZIP の `SLANGIDE` フォルダの中身（`SLANGIDE.COM`・`SLANGIDE.DAT`、`#INCLUDE` 用の `.LIB` ライブラリ、サンプル）をコピーします（VHD と D88 には収録済みです）。
2. LSX-Dodgers でそのドライブとフォルダへ移動し、`SLANGIDE` と入力します（例：`A:` → `CD \SLANGIDE` → `SLANGIDE`）。
   - 別のフォルダに配置した場合も、そのフォルダへ移動して `SLANGIDE` と入力すれば起動できます（例：`A:` → `CD \GAME\IDE` → `SLANGIDE`）。カレントフォルダに `SLANGIDE.DAT` があればそこを IDE フォルダとして認識します。
   - カレントフォルダに `SLANGIDE.DAT` がない場合（ルートディレクトリにいる場合など）は、カレントドライブの `\SLANGIDE` を参照します。
   - 引数でフォルダを指定して起動することもできます（`SLANGIDE A:\GAME\IDE`）。
   - `SLANGIDE.COM` と `SLANGIDE.DAT` は同一ビルドのペアです。別バージョンや別ビルドを混ぜないでください（混在すると `SLANGIDE: SLANGIDE.DAT is of another version.`、同バージョンの別ビルド同士なら `SLANGIDE: SLANGIDE.DAT is not in the right form.` で停止します）。

IDE は起動時に EMM の使用方式を以下のように自動選択します。

- **`E:` が RAM ディスクになっている場合**（LSX-Dodgers で `FORMAT E:` 済みの `E:` がある場合）: `E:` に `SLANGIDE.SWP`（約 377KB）を作成して作業領域として使用します。`E:` 上の他のファイルはそのまま維持されます。新規作成時に空き容量が不足している場合、IDE フォルダが HDD 上なら HDD モードで動作します（`No room on E: for the IDE: the hard disk is used (slower).` と表示。`E:` の中身はそのまま）。HDD 上でなければ起動できません（`SLANGIDE: not enough room on E: (make room, or FORMAT E:).`）。既存の `SLANGIDE.SWP` を再利用する場合は追加の空きは不要です。
  - `SLANGIDE.SWP` は IDE を終了しても残り、次回起動時に再利用されます（`Using E:SLANGIDE.SWP...` と表示され、再作成を省くため 2 回目以降の起動が速くなります）。不要になった場合は、IDE 終了後に `DEL E:SLANGIDE.SWP` で削除してかまいません（次回起動時に再作成されます）。
  - IDE の実行中、`E:` の `SLANGIDE.SWP` はファイラー等から開く・作成・削除・リネームできません。
  - `SLANGIDE: E:SLANGIDE.SWP could not be read; it was left as it was.` と表示された場合は、再度起動してください（`E:` の読み込みエラーであり、ファイル自体は変更されていません）。
  - `SLANGIDE.SWP` は `E:` のカレントフォルダ（通常はルート）に作成されます。`CD` で `E:` のカレントフォルダを変更すると、次回起動時に既存ファイルを見つけられず新規作成しようとします（空き不足で停止することがあります）。元のフォルダへ戻してから起動してください（ハングアップ後の復元用テキストもそのフォルダに保存されています）。
  - 不揮発性 EMM（電源を切っても内容が残る EMM）では、起動のたびに `E:` が RAM ディスクとして認識されます。`E:` を使わず EMM を IDE 専用として使いたい場合は、必要なファイルを別ディスクへ退避したうえで、LSX-Dodgers で `EMM 5`（`E:` の先頭を空き領域の 320KB 以降へ一時的にずらす）→ `SLANGIDE` 起動時の `The EMM holds a RAM disk (E:). Erase it for the IDE? (Y/N)` で `Y` を押してください。これにより EMM 先頭の RAM ディスク情報が消去され、IPL リセット後は `E:` として認識されなくなります。
- **それ以外の場合**: EMM を IDE 専用として使用します。
  - すでに IDE が使用していた EMM であればそのまま利用します。
  - 初回起動時（EMM 先頭に IDE のシグネチャがない場合）は `The IDE needs the EMM; what is in it now will be lost. Go on? (Y/N)` と確認されます。
  - EMM に RAM ディスクの痕跡が残っている場合は `The EMM holds a RAM disk (E:). Erase it for the IDE? (Y/N)` と確認されます。
  - いずれも `Y` を押すと EMM の内容は消去されます。必要なファイルがあれば事前に別ディスクへコピーしてください。
  - 使用が確定すると `Using the EMM...` と表示され、`SLANGIDE.DAT` の読み込みが完了するとエディタ画面になります（読み込み中はこのメッセージのまま待機します）。

`FORMAT E:` も `E:` の内容をすべて消去します。必要なファイルは事前にコピーしてください。

### EMM のない X1 での運用（HDD モード）

EMM がない環境でも、IDE フォルダが HDD（2MB 以上のドライブ）上にあれば、そのフォルダ内にスワップファイル `SLIDE00.SWP`〜`SLIDE46.SWP`（47 個、各 8KB 強）を作成して作業領域として使用します。

- **EMM が小さい（426KB 未満。純正の 320KB など）場合も、HDD モードで動作します。** 起動時に `The EMM is too small for the IDE: the hard disk is used (slower).` と表示されます。このとき IDE は EMM に一切書き込まないため、EMM 上の `E:`（RAM ディスク）の内容はそのまま残ります。
  - ただし `E:` を FORMAT 済みで、`E:` に `SLANGIDE.SWP`（約 377KB）を作れる空きがある場合は、従来どおり `E:` を使います（426KB 未満でも、たとえば 400KB の EMM なら `E:` が空けば入ります）。
- **EMM が十分でも、`E:` に `SLANGIDE.SWP` を作る空きが無い場合**（`E:` にファイルが多いなど）も、IDE フォルダが HDD 上なら HDD モードで動作します（`No room on E: for the IDE: the hard disk is used (slower).`）。`E:` の中身はそのまま残ります。速い EMM で使うには、`E:` の空きを作ってから起動してください。

- 初回起動時は `Making SLIDE??.SWP on the hard disk (about 380KB)...` と表示され、作成完了後にエディタが起動します（1 分ほどかかります）。
- **スワップファイルは IDE 終了後（`ESC Q`）も残り、次回起動時に再利用されます**（`Using SLIDE??.SWP on the hard disk...`）。2 回目以降の起動は高速化されます（30 秒ほど）。
- 作業領域内のコンポーネント（エディタ・コンパイラ・ライブラリ）が `SLANGIDE.DAT` と一致していれば、`SLANGIDE.DAT` の再読み込みも省略します（起動のたびに検証し、不一致なら読み込み直します）。
- 終了後もディスク容量を占有し続けます（1KB クラスタで約 423KB。クラスタサイズにより増減します）。不要になったら IDE 終了後に 47 個のファイルを削除してかまいません（次回起動時に再作成されます）。
- IDE の実行中、IDE フォルダおよびドライブのルートにある `SLIDE??.SWP` はファイラー等から開く・作成・削除・リネームできません（別フォルダの同名ファイルは操作可能です）。
- 初回起動時には HDD に約 450KB の空き容量が必要です（実データは約 380KB ですがクラスタ単位で切り上げられるため、クラスタが大きいディスクではさらに空きが必要です）。不足時は `SLANGIDE: not enough room on the hard disk (about 450KB).` で停止し、作成途中のファイルを削除します。
- **EMM 構成より動作は遅くなります**: エディタのスクロール、ファイル読み込み、コンパイル（2〜3 倍程度）、実行後の復帰（数秒増加）などに待ち時間が増えます。
- 大容量 HDD では LSX-Dodgers の `DIR` 等が遅く感じることがあります（空き容量計算のため FAT 全体を読み込む仕様によるもの）。必要に応じて LSX-Dodgers の `FAKEFREE` を併用できます（空き容量の表示仕様が変わるため、詳細は LSX-Dodgers のドキュメントを参照してください）。IDE 自体は HDD の空き容量を問い合わせないため、`FAKEFREE` の有無で IDE の速度は変わりません。
  - なお `FAKEFREE` の設定値は全ドライブの空き容量に適用されます。`E:` の RAM ディスク（`E:SLANGIDE.SWP`）を新規作成する際は IDE が `E:` の空きを問い合わせるため、`FAKEFREE` の値が小さい（約 380KB 未満）と実際の空きがあっても空き不足と判断し、IDE フォルダが HDD 上なら HDD モード、そうでなければ `SLANGIDE: not enough room on E: ...` で停止します（既存の `SLANGIDE.SWP` 再利用時は問い合わせません）。
- **LSX-Dodgers 1.62c での注意点**: IDE フォルダ内にファイルが多い場合（`.LIB` やサンプルをすべて置いた場合など）、`SLIDE??.SWP` の作成途中で停止することがあります。1.62c にはディレクトリが 1 クラスタ分埋まって拡張される際の不具合があるためです（HDD・FD 問わず、IDE 以外のファイル作成でも発生します）。1.63 では修正されています。
  - 空き容量が十分な場合: 作成したファイルが見えなくなり、`SLANGIDE: the files on the hard disk could not be used (another LSX?).` で停止します。
  - 空き容量が少ない場合（1.62c がディレクトリ拡張で 256 クラスタ確保しようとするため）: `SLANGIDE: not enough room on the hard disk (about 450KB).` で停止します。
  - いずれも IDE は見つかる範囲で作成途中の `SLIDE??.SWP` を削除しますが、見えなくなったファイルや拡張時のクラスタが残り、空き容量が減ったままになることがあります。配布の VHD と D88 内の `\SLANGIDE` はあらかじめ拡張済みのため発生しません（中身を別ディスクの新規フォルダへコピーした場合は引き継がれません）。手持ちの HDD で発生した場合は LSX-Dodgers を 1.63 に更新するか、配布 VHD を使用してください。
- 以下の状態ではファイルを作成・削除せず安全に停止します。
  - IDE フォルダに 47 個の一部しか存在しない（`SLANGIDE: some of SLIDE00.SWP-SLIDE46.SWP are not in the IDE's folder; ...`：初回起動の中断後など）。
  - IDE の形式ではないファイルがある（`SLANGIDE: SLIDE??.SWP in the IDE's folder is not the IDE's (another version?); ...`：旧バージョンの残りなど）。
  - 新規作成時（IDE フォルダに 1 つもない状態）にドライブのルートに同名ファイルがある（`SLANGIDE: SLIDE??.SWP is in the drive's root ...`）。LSX-Dodgers はディレクトリ読込失敗時にルートを操作する挙動があるため、ルート上の既存ファイルを保護する目的で確認しています（47 個の再利用時は確認しません）。
  - いずれも IDE が作成したファイルと確認できれば、`DIR` で確かめたうえで `DEL SLIDE00.SWP` のように個別名で削除してください（`SLIDE??.SWP` のようなワイルドカードを使うと `SLIDE47.SWP` 等 IDE 以外のファイルまで消える恐れがあります）。
- 実行するプログラムから IDE フォルダ内の `SLIDE??.SWP` を削除・書き換えしないでください（EMM モードで EMM を破壊するのと同様、IDE や HDD 上の他ファイルが破損する原因になります）。
- プログラム停止後（IPL リセット後）のテキスト復元は、EMM モードと同様に利用できます（後述）。

## キー操作

Next 版の `EXTEND` キーは、X1 版では **`ESC`** キーに対応します。`ESC` を押してから続けて 1 文字押します（`ESC R` で実行、`ESC C` でコンパイル、`ESC S` で保存、`ESC A` で名前を付けて保存、`ESC L` でファイラー、`ESC Q` で終了）。エディタ最下行の案内（`ESC: R run S save L load Q quit`）と `ESC` 押下時のガイド（`ESC: R run, C compile, ...`）も、エラーなどのメッセージも、`ESC` で表示されます。

| X1 のキー | 機能 |
|---|---|
| `ESC` の後に 1 文字 | Next 版の `EXTEND` コマンドと同じ |
| `F1`〜`F5` | `ESC R`・`ESC C`・`ESC S`・`ESC L`・`ESC M` |
| `→` `←` `↑` `↓` | カーソル移動 |
| `SHIFT` + `↑` `↓`、`ROLL UP`・`ROLL DOWN` | ページ移動 |
| `HOME` | 行頭・行末へ移動 |
| `DEL` | カーソル前の文字を削除（Backspace） |
| `INS` | カーソル位置の文字を削除（エディタは常に挿入モード） |
| `TAB` | タブを挿入（1 文字分の `→` マークで表示） |
| `BREAK`（`SHIFT + BREAK`・`CTRL + C` も可） | 確認プロンプトやファイラーをキャンセル |

キーを押し続けると約 0.5 秒後から 1 フレーム（1/60 秒）ごとにキーリピートします。X1turbo では画面内での `↓`・`←`・`→` 移動は 1 フレームあたり 1 文字進みます。`↑` や文字の連続入力、長い行の右端付近では 2 フレームあたり 1 文字になる場合があります（X1turbo 以外の X1 では `↓` も 2 フレームになることがあります）。

## ファイラー（ESC L）

IDE フォルダ以外のフォルダや他ドライブ（`E:` を含む）を開き、ファイルの読み込み・保存・リネーム・コピー・移動・削除ができます。`..` で親フォルダへ移動します。

- リネームは同一フォルダ内のみ有効です。別フォルダへの移動時は、コピーと内容の検証を完了してから元ファイルを削除します。
- ファイラーは `SLANGIDE.COM`・`SLANGIDE.DAT` の削除・リネーム・上書き（コピー／移動）を禁止しています。ただしエディタからの保存（`ESC S`・`ESC A`）ではファイル名を検証しないため、ソースコードを `SLANGIDE.COM` や `SLANGIDE.DAT` の名前で保存しないでください（IDE が起動できなくなります）。
- `E:` の `SLANGIDE.SWP`（IDE 作業領域、`E:` 上のどのフォルダでも同名ファイルが対象）をファイラーで削除・リネーム・上書きしようとすると `Used by the IDE: not that one.` と表示して拒否します。エディタからの保存でも上書きできません。

## 実行（ESC R）

`ESC R` でコンパイルして実行します。プログラムが終了すると実行画面のまま待機し、何かキーを押すとエディタへ戻ります。`BREAK` で中断した場合はキー待ちせずエディタへ戻ります（IDE データの整合性チェックの数秒間は実行画面のままです）。プログラムの `JP 0` や LSX-Dodgers の `Ctrl+C`・ディスクエラー（`Error!`）で LSX へ戻りかけた場合は、LSX 側のメッセージを読めるようキー入力を待ちます（`BREAK` 中断後に未クローズのファイルを閉じる際にディスクエラーが発生した場合も同様）。

- ソースコードを変更せずにもう一度 `ESC R` を押すと、再コンパイルを省略して直前の `ESC R` の結果をそのまま再実行します（`Compiled. No errors. (The text is the same: the last compile.)`）。グローバル変数は毎回初期値から開始します。ただし以下の場合は再コンパイルします：テキストを変更した（実行プログラム自身が変更した場合を含む）、間に `ESC C`・`ESC W` を実行した、前回コンパイルがエラーだった、`SOURCE.MAP` を書き出せなかった、実行プログラムが EMM 内のコンパイル結果を書き換えた、`E:SLANGIDE.SWP` 上で動作している。
- `#INCLUDE` で読み込む外部ファイルを差し替えてもエディタ上のテキストが変わっていなければ上のキャッシュが効きます。外部ファイルを更新した後は一度 `ESC C` で再コンパイルしてください（`ESC W` でも同様です）。

- `ESC R`・`ESC C`・`ESC W` を押すと最下行に `Compiling...` と表示され、コンパイラ画面（`SLANG compiler`）に切り替わります。実行前に `Compiled.` と表示されます。
- コンパイラ画面は上半分（12 行）を使用します。下半分はコンパイラのワークエリアとして使うため何も表示されません。エラーが多い場合は上の行からスクロールアウトします（エラーは最大 10 件で停止）。
- コンパイル中は最上行の右端で `o` が 1 マスずつ進み、進捗を示します。その左には現在の処理内容が表示されます：`Reading TILELIB.LIB`（`#INCLUDE` 読み込み）、`Compiling`（コンパイル）、`Linking`（ランタイムとのリンク）、`Writing SOURCE.MAP`（マップファイル書き出し）、`Finishing`（仕上げ）。ファイル読み込み中やマップ出力中は `o` の動きが一時止まることがありますが正常です。
- プログラム終了後、IDE は自身のデータが破壊されていないか検証します（数秒かかり、その間はプログラム画面のままです）。この間にキーを押すと IDE 画面へ切り替わり `Back to the IDE...` と表示され、検証完了後にエディタへ戻ります。破壊を検出した場合は `Reading SLANGIDE.DAT again...` と表示して再読み込みします。
- IDE 画面ではグラフィックを非表示にしています（パレットを黒に設定）。実行するプログラムもその状態で開始するため、グラフィックを表示する場合はプログラム内で `GRDISP(1);` を呼んでください（X1 プログラムの定石。`GRDISP(0);` で非表示）。また、グラフィックを使うプログラムは起動時に自分でグラフィック VRAM をクリアしてください（`ESC W` で作った COM を LSX から実行すると前の描画が残っていることがあります）。
- プログラムから IDE へ戻ると、IDE は画面状態をすべて初期化します（表示開始位置・プライオリティ・X1turbo モード・グラフィック VRAM）。これによりプログラムが画面設定を変更したまま終了しても IDE や次回実行が崩れません。ただし `G:` が RAM ディスク（グラフィック VRAM を使う LSX の `G:`）になっている場合はファイル保護のためグラフィック VRAM を消去しません（グラフィック描画プログラムを実行すると `G:` の内容は壊れます）。
- `ESC Q` で IDE を終了すると、LSX-Dodgers の画面サイズ（桁数・行数）を起動前の状態に戻します。グラフィックには触れないため（パレット設定は IDE 画面のままでグラフィックは非表示のまま）、グラフィックを表示する別プログラムは自分で `GRDISP(1);` を呼んでください。

- **実行の中断**: `SHIFT + BREAK` または `CTRL + C` を押します。
  - X1turbo では本体の CTC タイマー割り込みで `BREAK` を監視するため、ランタイムを呼ばない単純な無限ループでも中断できます。監視が有効になる条件は以下のとおりです。
    - LSX-Dodgers が本体の CTC を使用している（X1turbo では通常有効）。
    - プログラムが割り込みを許可している（`#ASM` で `DI` のまま回り続ける処理では止まりません）。
    - `IM 2` および LSX 割り込みベクタテーブルの `C0H` が維持されている（後述「BREAK 監視の割り込み」）。
    - CTC チャンネル 0（IDE が実行前に設定するタイマー）をプログラムが停止・変更していない。
  - ランタイム関数や LSX-Dodgers の呼び出し中（ファイル I/O 等）は、その呼び出しが完了するまで中断が保留されます。
  - 上記条件を満たさない場合（X1turbo 以外の X1 を含む）は、キー入力・画面出力・VSYNC 待ち・ファイル関数（`FOPEN`・`FPUTC`・`FCLOSE` 等）を呼んだタイミングでのみ中断されます。
  - `BREAK` キー単体で中断できるかは機種に依存します。止まらない場合は `SHIFT + BREAK` を使用してください。
- **リセットボタン（NMI）による復帰は保証しません。**
- 画面の桁数・行数の変更には LSX-Dodgers の `MODE.COM`（`MODE 40`、`MODE 80 25` など）を使用してください。
- **BREAK 監視の割り込み**: X1turbo の BREAK 監視は本体 CTC の割り込み（`IM 2`、LSX 割り込みテーブルのベクタ `C0H`）を使用します。`#ASM` で `IM` や `I` レジスタを変更したり、`C0H` のエントリを書き換えたりしたプログラムではこの監視は効かず、キー入力・画面出力・VSYNC 待ち・ファイル関数を呼び出したタイミングのみの中断になります。独自の割り込みテーブルを使う場合は `C0H` にもハンドラ（何もしないなら `EI` と `RETI`）を配置してください。
- **キーボード割り込み**: LSX-Dodgers はサブ CPU（キーボード制御 CPU）からの割り込み（ベクタ `C8H`）でキーを受信しています。IDE は実行前にこの設定を LSX 状態へ戻します。`#ASM` でサブ CPU のキー割り込みベクタ（`E4H` コマンド）を変更した場合は、終了前に `C8H` へ戻してください。戻さないと IDE 復帰後や LSX 上でキー入力が効かなくなります。

### プログラムがハングアップした後（IPL リセット）

実行したプログラムがハングアップして IPL リセットで LSX-Dodgers からやり直した場合、IDE を再起動すると `The IDE stopped while a program ran.` と表示され、実行前のテキストを復元するか確認されます（`Y` で復元）。

- 復元されたテキストにはファイル名が付いていません。`The text is back: save it with ESC A (名前 in フォルダ).` と表示されるので、`ESC A` で名前を付けて保存してください。
- `E:SLANGIDE.SWP` を作業領域とする構成でも、`SLANGIDE.SWP` を消していなければ同様に復元できます。
- 電源断で内容が消える揮発性 EMM の場合、電源を切った後は復元できません。

## COM ファイルの書き出し（ESC W）

`ESC W` でプログラムをスタンドアロンの COM ファイルとして書き出します。

- `ESC R` の直後に `ESC W` を押した場合は、COM 用の構成でコンパイルし直してから書き出します（`ESC R` のビルド結果は IDE 内実行向けのためそのまま COM にはしません）。`ESC C` の直後でテキストを変更していなければ、その結果を利用して書き出すことがあります。
- **大きな配列**（サンプルの `FURUI.SL`・`SLCOPY.SL` など）: 配列領域（`WORK`）の既定アドレスは `A000H` ですが、そこに収まらない場合は IDE がプログラム本体の直後へ自動配置して再コンパイルします（`The arrays did not fit: WORK after the code, compiled again.` と表示され、コンパイルが 2 回分実行されます）。ソース内で `WORK` を明示指定している場合は指定アドレスに配置します。
- **`SOROBAN.LIB`**（10 進浮動小数点演算）も使用できます。`#INCLUDE SOROBAN.LIB` と記述します（後述「ライブラリ（`.LIB`）」）。サンプルの `MANDEL.SL`（マンデルブロ集合のテキスト描画）は、PC 版 `slangc` でビルドしたものと同一の画面出力になります。

## サンプルプログラム

配布 ZIP の `SLANGIDE` フォルダ（および VHD の `\SLANGIDE`）に X1 版のサンプルプログラムを収録しています（SLANG の公式サンプルをベースに、X1 の画面で文字化けしないようコメントを英語化したもの。`LINE.SL` と `MUSIC.SL` は本 IDE 向けの新規サンプルです。リポジトリでは `samples-x1/`）。`SLANGIDE.D88`・`SLANG.D88` には一部のみ収録しています（前述「配布 ZIP の構成」）。

- IDE フォルダ（`\SLANGIDE`）に配置し、`ESC L` のファイラーから開きます。各サンプルの一覧は ZIP 内の `SAMPLES.md`（リポジトリでは `samples-x1/README.md`）を参照してください。
- サンプルが `#INCLUDE` で読み込むライブラリ（`.LIB`）は IDE フォルダ内のファイルを使用します（後述「ライブラリ（`.LIB`）」）。
- `SLTYPE.SL`・`SLCOPY.SL` は LSX-Dodgers のコマンドライン引数でファイル名を受け取ります。`ESC R` では引数を渡せないため、`ESC W` で COM ファイルを作成し、LSX から `SLTYPE ファイル名`・`SLCOPY コピー元 コピー先` のように実行してください。`SLCOPY` のコピー先にはコピー元と異なる新しいファイル名を指定してください（出力先を作成した時点で同名ファイルは空になります）。
- `MUSIC.SL` はカレントフォルダ（`ESC R` 時は IDE フォルダ）にある `PSGAKM.BIN`・`BGM.AKM`・`SE.AKX` を読み込みます（後述「Arkos Tracker の楽曲再生」）。
- `CPMIOTST.SL` はカレントフォルダに `TEST.DAT`・`AAA.DAT`・`BBB.DAT` を作成（既存ファイルは上書き）します。同名ファイルがないフォルダで実行してください。X1（LSX-Dodgers）では 2 回の `FREAD` はどちらも `200` を返します（コメント内の `256`・`128` は CP/M 環境での値です）。

## ライブラリ（`.LIB`）

`#INCLUDE` で使用するライブラリは、配布の `SLANGIDE` フォルダに IDE とセットで収録しています。

| ライブラリ | 用途・概要 | ビルド済み内蔵 |
|---|---|---|
| `TILELIB.LIB` | 背景タイル描画（PCG とテキスト VRAM） | あり |
| `SPRLIB.LIB` | 前景スプライト描画（グラフィック VRAM） | あり |
| `CHIPLIB.LIB` | 8×8 チップによる総合グラフィック | あり |
| `UILIB.LIB` | グラフィック VRAM 上の HUD（文字・塗りつぶし・枠） | あり |
| `TILESPR.LIB` | `TILELIB` と `SPRLIB` の統合利用（内部で 2 つを `#INCLUDE`） | 内部 2 つはあり |
| `SOROBAN.LIB` | 10 進浮動小数点演算 | なし |
| `GRAPH.LIB` | グラフィックライブラリ V2.1（線・円・塗りつぶし・3D など） | なし |
| `GRAPHF.LIB` | `GRAPH.LIB` に `FLOAT` とカラー拡張を追加したもの | なし |

- **`TILESPR.LIB` を使うときは、`TILELIB.LIB`・`SPRLIB.LIB` を一緒に `#INCLUDE` しないでください。** `TILESPR.LIB` が中でこの 2 つを読み込むため、2 回読み込まれて `Name already defined` で止まります（エラーは `SPRLIB.LIB Line 41` のように、ライブラリの中の行を指します）。`CONST _FLOAT=1;` で `GRAPH.LIB` を使うときの `SOROBAN.LIB` も同じです（`GRAPH.LIB` が中で読み込むので、`SOROBAN.LIB` は書きません）。
- **`#INCLUDE` は編集中のファイルと同じフォルダから読み込みます。** IDE フォルダ以外でプログラムを書く場合は、使用する `.LIB` を同じフォルダへコピーしてください。
- **ビルド済み内蔵（プリビルド）**: `TILELIB`・`SPRLIB`・`CHIPLIB`・`UILIB` は、あらかじめビルド済みの機械語データを `SLANGIDE.DAT` に内蔵しています。`#INCLUDE` した `.LIB` が同梱版と 1 バイトも違わなければ内蔵データを使用します（一致確認のため `.LIB` ファイル自体は読み込みます）。異なるファイル（別バージョンの SLANG の `.LIB` 等）の場合や、内蔵ビルドと異なるオプションを指定した場合（`CHIPLIB.LIB` の前で `CONST _CHIP_VVRAM_OVERRIDE = 1;` により仮想画面サイズを変更した場合）は、自動的にソースからコンパイルします。その場合はコンパイル時間が延び、下のシンボルテーブルも大きく消費するため、**IDE に同梱の `.LIB` をそのまま使用してください。**
- その他のライブラリは毎回ソースからコンパイルします。`GRAPH`・`GRAPHF`・`SOROBAN` が呼び出す下位ランタイム（MAGIC・SOROBAN）は IDE 側のランタイムに内蔵済みです。
- `.LIB` ファイル内のコメントは日本語のままのため、IDE のエディタで開くと文字化けします（コンパイルには影響ありません）。
- SLANG 本体の `include/` にある他機種向け `.LIB`（`MSXGRP.LIB`・`C64_*.LIB`）は X1 では使用しません。

### シンボルテーブル使用量の目安

コンパイラは変数・関数・定数などの識別子を「シンボルテーブル」に登録します。X1 版のシンボルテーブル容量は 5,591 バイトで、上限に達すると `Symbol table full` で停止します。

- 識別子 1 つあたり「名前の文字数 + 約 15 バイト」を消費します（5 文字の名前で約 20 バイト）。
- 空のプログラムでもコンパイラ組み込みシンボルで約 470 バイト使用します。
- 関数内の識別子（引数・ローカル変数）はその関数のコンパイル終了時に解放されます。蓄積するのはグローバル識別子と、最も大きい関数内のローカル識別子です。
- ライブラリを `#INCLUDE` した際の消費量目安（ライブラリ単体分、エミュレータ環境での実測値）は以下のとおりです。

| ライブラリ | ビルド済み内蔵を使用時 | ソースからコンパイル時 |
|---|---|---|
| `TILELIB.LIB` | 約 640 バイト | 約 1,810 バイト |
| `SPRLIB.LIB` | 約 300 バイト | 約 1,760 バイト |
| `CHIPLIB.LIB` | 約 1,050 バイト | 約 4,430 バイト |
| `UILIB.LIB` | 約 300 バイト | 約 1,420 バイト |
| `TILESPR.LIB` | 約 1,050 バイト（`TILELIB`・`SPRLIB` 分を含む） | — |
| `SOROBAN.LIB` | 約 990 バイト | （常にソースから） |
| `GRAPH.LIB` | 機能選択により約 1,470〜3,350 バイト（`_FLOAT=1` で `SOROBAN.LIB` 込みが最大） | （常にソースから） |
| `GRAPHF.LIB` | 機能選択により約 1,510〜2,770 バイト | （常にソースから） |

大規模プログラムで `Symbol table full` になった場合は、ライブラリの不要な機能を無効化する（`GRAPH.LIB` の `_GHIN` 等）、グローバル識別子を減らす、識別子名を短くする、といった対策を試してください。

## Arkos Tracker の楽曲再生

サンプル `MUSIC.SL` は、Arkos Tracker の楽曲と効果音を PSG で再生します（`ESC R` で実行。`1`・`2`・`3` で効果音、`P` で一時停止／再開、`SPACE` で終了）。

- **使用ファイル**（IDE フォルダに収録）: プレイヤー `PSGAKM.BIN`（Arkos Tracker の AKM プレイヤーを SLANG-compiler の X1 用ソースから `8000H` 向けにビルドしたもの。MIT ライセンス、全文は `SLANGIDE/ARKOS.TXT`）、楽曲 `BGM.AKM`、効果音 `SE.AKX`。プログラムはこれらをカレントフォルダから読み込みます。`ESC R` 実行時のカレントフォルダは IDE フォルダ（`\SLANGIDE`）です（`ESC L` で別フォルダのソースを開いていても同様）。`ESC W` で書き出した COM を LSX から実行した場合は LSX のカレントフォルダになります。
- **固定アドレス**: プレイヤーは `8000H`、楽曲は `B000H`、効果音は `C000H` に配置する前提でビルド・エクスポートされています。自作の曲を鳴らす場合は Arkos Tracker でこれらのアドレスに合わせてエクスポートし、`MUSIC.SL` の `SONG`・`EFFECTS`（読み込みバイト数）をファイルサイズに合わせて変更してください。楽曲は `B000H`〜`BFFFH`（4KB）、効果音は `C000H`〜`C8FFH`（`C900H` 以降は実行時スタック）に収め、プログラム本体と配列（`WORK` は `A000H` から）が `8000H`〜`88FCH`（プレイヤー領域）と重ならないようにしてください。
- **呼び出し方**: プレイヤーの各エントリは `MACHINE ARKOS_INIT(1):$8000;` のように `MACHINE` 宣言で呼び出します（Next 版の `MUSIC.SL` と同じ構成）。ただし効果音再生（`8012H`）は効果音番号を `L`、チャンネルを `H` で受け取るため、`番号 + チャンネル * 256` の 1 ワードで渡します。一時停止（`8009H`）と終了（`801BH`）は消音処理中にスタックをプレイヤー内部テーブルへ向けるため、`MUSIC.SL` のように割り込み禁止（`DI`）で呼び出してください。
- **フレーム駆動**: `ARKOS_INIT(0)`（CTC を使わないモード）で初期化し、1 フレームごとに `ARKOS_PSG_PROC()` を呼び出して演奏を進めます。IDE が BREAK 監視に CTC を使用するため、CTC 自動割り込み再生は使いません。
- **終了・消音**: `SPACE` 終了時は `ARKOS_PSG_END()` が消音します。プレイヤーは一時停止・終了時に PSG レジスタ 7（ミキサー）を `BFH`（ジョイスティックポート B を出力）にするため、`MUSIC.SL` では直後に `3FH`（両ポート入力）へ戻しています。`BREAK` 中断時でも IDE へ戻ると自動で PSG を消音（音量 0、レジスタ 7 を `3FH`）します。`ESC W` で書き出した COM を LSX から実行している際に `BREAK` で止めた場合は音が残ることがあります。
- X1 の PSG クロックは 2MHz、フレームレートは 60Hz です（プレイヤーは X1 用にビルド済み）。

## X1 版 IDE での未対応ライブラリ

以下のライブラリは X1 版 IDE では現在未対応です（PC 版の `slangc` では従来どおり使用できます）。

- SGL（`libx1_sgl_lsx`）
- `MAGBASE`・`MAGLOAD`（`libmag`）
- `ARKOS`・`BANJO` の組み込み関数（`ARKOS_INIT` 等）。プレイヤーアドレスを `CONST ASM` で渡す構造のため IDE 内のランタイムから参照できず `The runtime needs a function that is not defined` になります。Arkos Tracker の楽曲は、サンプル `MUSIC.SL` のようにプレイヤーのエントリを `MACHINE` で直接呼び出して再生できます（前述「Arkos Tracker の楽曲再生」）。

## つまずきやすい所

- **PCG の中身は、電源を入れたときは決まっていません**: エミュレーターでは PCG がすべて 0（黒）で始まりますが、実機の X1 では、電源を入れた直後の PCG に何が入っているか決まっていません。PCG の属性（属性 VRAM のビット 5）で表示する文字は、**空白も含めて、すべて `PCGDEF` で定義してください**。定義していない文字は、実機ではゴミとして表示されます。`TILELIB.LIB` の `TILE_INIT()` は画面全体を PCG の属性の `$20` で埋めるので、`$20` の定義も要ります。0 で定義する例（`PCGDEF` は 1 文字ごとに約 1/60 秒かかります）:

  ```
  ARRAY BYTE BLANK[23];                       // 0 が 24 バイト（WORK は実行開始時に 0 になる）
  PCGDEF(' ', BLANK);                         // 空白（$20）
  FOR I = '0' TO '9' [ PCGDEF(I, BLANK); ];   // 数字
  ```

  サンプルの `STARS_X1.SL`・`TILETEST.SL`・`TILSPR.SL` も、PCG の属性で表示する空白をこのように定義しています。数字などをふつうの文字で表示したい所は、PCG の属性を付けないのも手です（`STARS_X1.SL` は、星の数を表示するいちばん上の行に PCG の属性を付けていません）。
- **LSX-Dodgers 1.62c でのディレクトリ拡張不具合**: 1.62c ではフォルダ内のファイルが増えて 1 クラスタ分を超えると LSX 側の不具合が発生し、ファイル配置や HDD モードの `SLIDE??.SWP` 作成に失敗することがあります。LSX-Dodgers 1.63 以降を使うか、配布の VHD / D88 を使用してください（詳細は前述「EMM のない X1 での運用（HDD モード）」）。
- **ディスクに読めない領域がある場合（LSX-Dodgers 1.62c・1.63）**: 別フォルダのファイルを削除・作成・リネームする際に LSX がそのフォルダを読み込めないと、LSX がそのフォルダの代わりにドライブのルートを使うため、ルートにある同名ファイルを書き換えてしまうことがあります。IDE は後続チェックでエラーを出しますが、ルート側のファイルはすでに変更されています。**LSX-Dodgers 1.64 ではルートを代わりに使う動作がなくなり、読めないフォルダの操作はエラーになります**（配布の VHD・D88 は 1.64 です）。
- **実行後に `SLANGIDE lost; start again.` と表示された場合**: 実行したプログラムが EMM 上の IDE 領域を書き換えました。LSX-Dodgers に戻るため、IDE を再起動してください。

## X1 版固有のメッセージ一覧

| メッセージ | 意味・対処 |
|---|---|
| `SLANGIDE: the IDE's folder is not there (default \SLANGIDE).` | IDE フォルダが見つからない |
| `SLANGIDE: SLANGIDE.DAT is not in the IDE's folder.` | `SLANGIDE.DAT` が IDE フォルダにない |
| `SLANGIDE: the EMM is too small (426KB or more needed),` `and the IDE's folder is not on a hard disk (LD-hdd).`（2 行） | EMM が小さく（426KB 未満）、かつ IDE フォルダが HDD 上にない。IDE を HDD 上に置けば HDD モードで動作する（「EMM のない X1 での運用（HDD モード）」） |
| `SLANGIDE: no EMM, and the IDE's folder is not on a hard disk (LD-hdd).` | EMM がなく、かつ IDE フォルダが HDD 上にない（FD 上にある、LD-hdd 未導入、または常駐ソフトが多く HDD モード用領域を確保できない） |
| `SLANGIDE: SLIDE??.SWP is in the drive's root (or the IDE's folder could not be read); it was left as it was.` | HDD モード：ドライブのルートに `SLIDE??.SWP` が存在する（IDE のファイルと確認できれば個別名で削除してから再起動） |
| `SLANGIDE: some of SLIDE00.SWP-SLIDE46.SWP are not in the IDE's folder; the others were left as they were (delete them).` | HDD モード：47 個の一部しか存在しない（初回起動中断後など）。残りを個別名で削除してから再起動 |
| `SLANGIDE: SLIDE??.SWP in the IDE's folder is not the IDE's (another version?); it was left as it was.` | HDD モード：IDE 形式でない `SLIDE??.SWP` がある（旧バージョンの残りなど）。IDE のファイルと確認できれば 47 個を削除してから再起動 |
| `SLANGIDE: not enough room on the hard disk (about 450KB).` | HDD モード：スワップファイル作成に必要な空き容量が不足している |
| `SLANGIDE: needs LSX-Dodgers 1.62c or later for the X1.` | LSX-Dodgers のバージョンが古い（1.62 より前）か、X1 版 LSX-Dodgers ではないか、内部の作業領域の位置が IDE の想定と異なる。1.62c 以降（配布の VHD・D88 の 1.64 など）で起動する |
| `SLANGIDE: the files on the hard disk could not be used (another LSX?).` | HDD モード：作成したスワップファイルを IDE の方式で読み込めなかった（対応外バージョンの LSX-Dodgers や 1.62c のディレクトリ拡張不具合など） |
| `SLANGIDE: disk error.` | HDD モード：スワップファイルの読み書きに失敗した（IDE を終了。未保存テキストは失われる） |
| `SLANGIDE: not enough room on E: (make room, or FORMAT E:).` | `E:` に `SLANGIDE.SWP` を作成する空き容量がない（`FORMAT E:` は `E:` を消去するため必要なファイルは事前に退避） |
| `SLANGIDE: E:SLANGIDE.SWP is not the IDE's; it was left as it was.` | `E:` 上の `SLANGIDE.SWP` が IDE の形式と一致しない（異常終了後の作りかけ等）。IDE のファイルと確認できれば `DEL E:SLANGIDE.SWP` で削除して再起動 |
| `SLANGIDE: too much is resident above the TPA.` | LSX-Dodgers の空きメモリが不足している（常駐プログラムを減らす） |
| `SLANGIDE lost; start again.` | 実行したプログラムが IDE の領域を破壊した |
| `SLANGIDE: the keyboard (sub CPU) does not answer.` | キーボード用サブ CPU が応答しない（電源を入れ直す） |
| `Not run (step R, code 4).` | 実行前にキーボード設定を LSX 状態へ戻せなかったため実行を中止した（テキストは無事。再度 `ESC R`） |
| `SLANGIDE: LSX's keys could not be set again; turn the power off and on.` | LSX 復帰時にキーボード設定を戻せなかった（LSX でキーが効かない場合あり。電源を入れ直す） |
| `The IDE stopped while a program ran.` | 前回実行したプログラムが途中で停止した（テキストを復元するか確認） |

## コマンドライン版（`SLANG.COM`）

`SLANG.COM` は、エディタを持たないコマンドライン版のコンパイラです。LSX-Dodgers のプロンプトで `SLANG HELLO` と入力すると、`HELLO.SL` をコンパイルして同じフォルダに `HELLO.COM` を作ります。コンパイラは IDE と同じもので、作られる COM は IDE の `ESC W` で書き出したものとバイト単位で同じです。IDE より必要な EMM が小さく、純正の 320KB の EMM とフロッピーだけの X1 でも動作します。

### 必要な環境

- X1turbo（turboZ を含む）、LSX-Dodgers 1.62c 以降（X1 版）。IDE と同じく、LSX-Dodgers 内部の固定アドレスに依存しています。
- **EMM 312KB 以上**（純正の 320KB で足ります）。EMM がない場合や 312KB に満たない場合は、`SLANG: no EMM. SLANG needs an EMM of 312KB or more.`（または `SLANG: the EMM is too small. ...`）と、次の行に `(SLANGIDE runs on a hard disk without one.)` と表示して終了します。HDD のある X1 では、IDE が HDD モードで動作します（前述「EMM のない X1 での運用（HDD モード）」）。
- **`E:` を RAM ディスクにしていると使えません。** LSX-Dodgers で `FORMAT E:` した `E:` があると、`SLANG: E: is a RAM disk on the EMM, so SLANG cannot use the EMM.` と、次の行に `Without E: (do not FORMAT E:), a 320KB EMM is enough.` と表示して終了します。EMM にも `E:` の中身にも触れません。
  - `E:` を使わなければ（`FORMAT E:` しなければ）、320KB の EMM で動作します。320KB の EMM では、コンパイラの作業領域（312KB）と `E:` を両方は置けないためです。
- HDD は必須ではありません。FD だけでも動作するはずですが、実機では未確認です（エミュレータでの動作は確認済みです）。問題があれば、[GitHub の Issue](https://github.com/h-o-soft/slangide/issues) で報告してください。

### 配置

- **`SLANG.D88`**: FD に書き出すかエミュレータへマウントして起動し、`CD \SLANGIDE`、`SLANG MANDEL` のように入力します。
  - **自作のプログラムは、ドライブ 1 のディスクに置くことをおすすめします。** `PATH A:\SLANGIDE` としておけば、`B:` に移って `SLANG GAME` と入力するだけでコンパイルできます（`SLANG.DAT` も `PATH` のフォルダから探します。下記）。`#INCLUDE` で `.LIB` を使う場合は、使う `.LIB` も同じフォルダへコピーしてください。
- **VHD・`SLANGIDE` フォルダ**: `SLANG.COM` と `SLANG.DAT` は `\SLANGIDE` にあります（IDE と同じフォルダ）。`SLANGIDE` フォルダから自分のディスクへ配置する場合は、`SLANG.COM` と `SLANG.DAT` を同じフォルダにコピーしてください。
- `SLANG.DAT` は、次の順に探します。
  1. カレントフォルダ。
  2. カレントドライブの `\SLANGIDE`。
  3. LSX-Dodgers の `PATH` に設定した各フォルダ（`PATH A:\SLANGIDE;B:\TOOLS` など）。各フォルダは、ドライブのルートからのパスとして扱います。ドライブを省略したフォルダはカレントドライブ、ドライブ名だけ（`B:`）はそのドライブのカレントフォルダです。
  - どこにもない場合は `SLANG: SLANG.DAT is not in the current folder, \SLANGIDE or the PATH.` と表示します。
  - `SLANG.COM` と `SLANG.DAT` は同一ビルドのペアです。別バージョンを混ぜないでください（`SLANG: SLANG.DAT is of another version.` などで停止します）。
- **EMM**: 初めて使う EMM では、IDE と同じように `The compiler needs the EMM; what is in it now will be lost. Go on? (Y/N)` と確認されます（RAM ディスクの痕跡がある場合は `The EMM holds a RAM disk (E:). Erase it for the compiler? (Y/N)`）。`Y` を押すと EMM の内容は消去されます。`N` を押すと `SLANG: the EMM was left as it was.` と表示し、EMM に触れずに終了します。
  - EMM の使い方は IDE と共通です。IDE とコマンドライン版を交互に使っても、確認されるのは最初の 1 回だけです。
  - ただし、IDE で実行したプログラムが止まった後（前述「プログラムがハングアップした後（IPL リセット）」）に、IDE を起動する前にコマンドライン版を使うと、IDE のテキストは復元できなくなります。先に IDE を起動してテキストを保存してください。
  - 2 回目からは、EMM に残っているコンパイラ・ライブラリを確かめて再利用するため、`SLANG.DAT` の大部分を読み直しません。実行したプログラムが EMM を書き換えていた場合は、その部分だけ読み直します。

### 使い方

```
SLANG [/M] NAME[.EXT]
```

- `NAME.SL` をコンパイルし、同じフォルダに `NAME.COM` を作ります。拡張子を省略すると `.SL` を補います。
- `/M` を付けると、マップファイル `NAME.MAP`（IDE の `SOURCE.MAP` と同じ形式）も作ります。
- 名前にはドライブとフォルダを付けられます（例：`SLANG B:\WORK\GAME`）。出力は、ソースと同じフォルダに作ります。
- `#INCLUDE` のファイルは、IDE で編集中のファイルのフォルダを起点に探すのと同じ決まりで探します。名前だけ（`PART.LIB`）は**ソースのあるフォルダ**から、フォルダの付いた名前（`SUB\PART.LIB`）はドライブのルートから（`\SUB\PART.LIB`）、ドライブ名だけを付けた名前（`A:PART.LIB`）はそのドライブの LSX-Dodgers のカレントフォルダから探します。
- 引数を付けずに実行すると、使い方（`SLANG [/M] NAME[.SL]: NAME.COM from NAME.SL (/M: NAME.MAP too).`）を表示します。

成功すると、次のように表示します。

```
SLANG compiler
HELLO.COM: 274 bytes (0100H-0211H)
```

コンパイルエラーがあると、エラーのある行と内容を表示し、最後に `Compile failed: n error(s).` と表示します。このとき、`NAME.COM` は作りません（前からある `NAME.COM` はそのまま残ります）。

- **終了コードはありません。** LSX-Dodgers には終了コードを返す手段がないため、成功でも失敗でも同じように LSX-Dodgers に戻ります。バッチファイルで成否によって処理を分けることはできません。
- 名前は 8.3 の形（名前 8 文字・拡張子 3 文字まで）にしてください。収まらない名前は、ファイルを開く前に `SLANG: not an 8.3 name: NAME` と表示して終了します。
- 出力がソースや読み込んだファイルを上書きしないように、次の場合は書きません。
  - 拡張子が `.COM`・`.MAP` のソースは、コンパイルしません（`SLANG: the source must not be a .COM or .MAP file.`）。
  - コンパイル中に読み込んだファイル（`#INCLUDE` など）に `NAME.COM` と同じ名前のものがあると、`NAME.COM` を書きません（`NAME.COM was not written: the compile read a file of that name.`）。`NAME.MAP` と同じ名前のものがあると、`NAME.MAP` だけを書きません（`Warning: NAME.MAP was not written.`）。
- 書き出し中に書き込みが失敗した場合や、LSX-Dodgers のディスクエラー（`Error!`）で LSX-Dodgers に戻った場合は、書きかけのファイルを消します。このとき、前からあった同じ名前のファイルも残りません。

### 途中で止める

コンパイル中に **`SHIFT + BREAK`**（または `CTRL + C`）を押し続けると、コンパイルを止めます。

- **止めると、何も表示せずに LSX-Dodgers のプロンプトに戻ります。** LSX-Dodgers 自身の `BREAK` の処理が画面への表示を打ち切るため、メッセージを出せません。
- 止まるのは出力のファイルを開く前なので、前からある `NAME.COM`・`NAME.MAP` はそのまま残ります。
- 起動直後（`SLANG.DAT` の読み込み中など、`SLANG compiler` と表示されるまで）は、押してもすぐには止まりません。`SLANG compiler` の表示のところで LSX-Dodgers が止めるか、そのままコンパイルが続きます。
- `BREAK` キー単体で止まるかは機種に依存します。止まらない場合は `SHIFT + BREAK` を使用してください。

### かかる時間

実機（X1turbo、HDD）での目安です。いずれも 2 回目から（EMM にコンパイラが残っている状態）の時間で、計測用プログラムの読み込み（1〜2 秒）を含みます。

| ソース | 時間 |
|---|---|
| `HELLO.SL`（数行） | 約 7 秒 |
| `FURUI.SL` | 約 10 秒 |
| `CHIPTEST.SL` | 約 30 秒 |

FD での目安は次のとおりです。エミュレータ（4MHz、2D の FD、320KB の EMM）での値です（`ENTER` を押してからプロンプトに戻るまで）。

| ソース | 1 回目 | 2 回目から |
|---|---|---|
| `HELLO.SL`（数行） | 約 20 秒 | 約 13 秒 |
| `MANDEL.SL`（`/M`） | — | 約 30 秒 |

FD での時間の多くは、FD からの `SLANG.DAT` とソースの読み込み、EMM に残したコンパイラの検査、`NAME.COM` の書き込みです。

### コマンドライン版のメッセージ一覧

| メッセージ | 意味・対処 |
|---|---|
| `SLANG [/M] NAME[.SL]: NAME.COM from NAME.SL (/M: NAME.MAP too).` | 使い方。引数がない、または正しくない |
| `SLANG: not an 8.3 name: NAME` | 名前が 8.3 の形に収まらない |
| `SLANG: the source must not be a .COM or .MAP file.` | ソースの拡張子が `.COM` か `.MAP` |
| `SLANG: needs LSX-Dodgers 1.62c or later for the X1.` | LSX-Dodgers のバージョンが古いか、X1 版ではない |
| `SLANG: too much is resident above the TPA.` | LSX-Dodgers の空きメモリが不足している（常駐プログラムを減らす） |
| `SLANG: the current folder could not be read.` | カレントフォルダを読めなかった |
| `SLANG: the source's folder is not there.` | ソースのフォルダ（またはドライブ）が見つからない |
| `SLANG: SLANG.DAT is not in the current folder, \SLANGIDE or the PATH.` | `SLANG.DAT` が見つからない（前述「配置」） |
| `SLANG: SLANG.DAT is of another version.` | `SLANG.DAT` が `SLANG.COM` と別のバージョン（同じ ZIP の 2 つを置き直す） |
| `SLANG: SLANG.DAT is not in the right form.`、`SLANG: SLANG.DAT ends too early.`、`SLANG: SLANG.DAT is damaged.`、`SLANG: SLANG.DAT is damaged or not of this SLANG.COM.` | `SLANG.DAT` が壊れている、または別のビルドのもの（同じ ZIP の 2 つを置き直す） |
| `SLANG: no EMM. SLANG needs an EMM of 312KB or more.`（次の行に `(SLANGIDE runs on a hard disk without one.)`） | EMM がない（前述「必要な環境」） |
| `SLANG: the EMM is too small. SLANG needs an EMM of 312KB or more.`（次の行は同上） | EMM が 312KB 未満 |
| `SLANG: E: is a RAM disk on the EMM, so SLANG cannot use the EMM.`（次の行に `Without E: (do not FORMAT E:), a 320KB EMM is enough.`） | `E:` が RAM ディスクになっている（前述「必要な環境」） |
| `SLANG: the EMM was left as it was.` | EMM の確認で `N` を押した |
| `SLANG: the source is not there.` | ソースが見つからない |
| `SLANG: the source could not be read.` | ソースを読めなかった |
| `SLANG: the source is 64K or longer.` | ソースが 64KB 以上 |
| `Compile failed: n error(s).` | コンパイルエラーがあった（`NAME.COM` は作らない） |
| `ORG or WORK outside 0100H-CCFFH`、`Areas overlap or leave 0100H-CCFFH` | コードや変数が 0100H〜CCFFH に収まらない（コンパイルエラー。IDE の `ESC W` と同じ） |
| `The arrays did not fit: WORK after the code, compiled again.` | 配列が既定の位置に収まらなかったため、`WORK` をコードの後ろに置いてコンパイルし直した（エラーではない） |
| `SLANG: not a COM: ORG is not 0100H.` | COM は 0100H から実行されるため、`ORG` で 0100H 以外を指定したプログラムは書き出せない |
| `SLANG: no code to write.` | 書き出すコードがない |
| `NAME.COM was not written (error xxH).` | 書き込みに失敗した（ディスクの空き・書き込み禁止を確かめる） |
| `NAME.COM was not written: the compile read a file of that name.` | 読み込んだファイルに `NAME.COM` と同じ名前のものがある |
| `Warning: NAME.MAP was not written.` | `NAME.MAP` を書かなかった。読み込んだファイルに同じ名前のものがあるか、書き込みに失敗した。`NAME.COM` は作る |

## ライセンス

- SLANG IDE 本体は MIT ライセンスです（ZIP 内の `LICENSE.txt`）。
- 同梱している第三者著作物（SLANG ランタイム、ライブラリ、サンプル、MAGIC、Arkos Tracker プレイヤー、LSX-Dodgers 1.64、LD-hdd ブートローダ）の詳細は `THIRD_PARTY_NOTICES.md` にまとめています。ライセンス全文は `LICENSE-SLANG.txt`・`LICENSE-APACHE-2.0.txt`・`LICENSE-GRAPH_LIB.txt`・`LICENSE-LSX-Dodgers.txt`・`LICENSE-LD-hdd.txt`・`SLANGIDE/ARKOS.TXT` を参照してください。
- **`ESC W` やコマンドライン版で生成した COM ファイルを再配布する場合は、`LICENSE-SLANG.txt` と `LICENSE-APACHE-2.0.txt` を同梱してください。** `GRAPH.LIB`・`GRAPHF.LIB` を `#INCLUDE` した COM ファイルにはそのコードが含まれるため、`LICENSE-GRAPH_LIB.txt` も同梱してください。詳細は `THIRD_PARTY_NOTICES.md` を参照してください。
