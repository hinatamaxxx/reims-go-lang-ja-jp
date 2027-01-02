# Reims-Go 日本語言語パック (`community.lang.ja-jp`)

[Reims-Go](https://github.com/Nwflower/Reims-Go) に日本語（`ja-JP`）インターフェースを提供する L1 宣言的言語パックプラグインです。

## 特長

- **バージョン別カバー率**：
  - `Reims-Go main`（`de7f5ca3` 時点・2,232 キー）：**2,232 / 2,232（100%）** — 全 7 ドメイン（`core`・`vm`・`wizard`・`settings`・`plugins`・`native`・`macosGlossary`）と `{shortcut}` プレースホルダー（Windows `Ctrl+Enter` / macOS `⌘↩`）に完全対応。
  - `Reims-Go v0.3.1`（現行安定版・2,091 キー）：**2,091 / 2,091（100%）** — `{shortcut}` プレースホルダー対応済み。
  - `Reims-Go v0.3.0`（旧版・2,033 キー）：`v1.1.0` は `engines.reims-go: ">=0.3.1"` としています（`v0.3.0` は `{shortcut}` を展開しないため、`v0.3.0` をご利用の方は [v1.0.0 リリース](https://github.com/hinatamaxxx/reims-go-lang-ja-jp/releases/tag/v1.0.0) の `.zip` を手動インポートしてください）。
- **macOS 公式日本語用語に準拠**：ディスクユーティリティ、消去、GUIDパーティションマップ、表示 › すべてのデバイスを表示、macOSを再インストール、復旧、設定アシスタントなど、Apple 公式の日本語 macOS 表記に統一しています。
- **内蔵・公式プラグインおよびゲストドライバーの日本語化**：`pluginOverrides` により、`Reims-Go v0.3.0` ではプラグイン名・説明・メニュー・ビュー・パネル・イメージソース・プラグイン設定のタイトルおよび説明を日本語化します。テーマ名・`x-enumLabels`（選択肢ラベル）・ゲストドライバーのスキーマ（`builtin.driver.*` / `reims.driver.*` / `builtin.runtime.*`）の上書きもあらかじめ同梱しており、今後 `pluginOverrides` の拡張に対応したホスト版では自動的に反映されます。
- **実行コードゼロの安全な L1 パッケージ**：配布 `.zip` は UTF-8 JSON 翻訳ファイル・モノクロ SVG アイコン・ドキュメントのみで構成されており、ネイティブ実行ファイルやスクリプトを含みません。

## インストール方法

### 1. Reims-Go プラグインマーケットからインストール（推奨）

1. Reims-Go を開き、左サイドバーの **「プラグイン」** → **「マーケット」** タブを開きます。
2. カテゴリで **「言語パック」** を選ぶか、`日本語` で検索します。
3. **「日本語言語パック」** をインストールして有効化します。
4. **「環境設定」** → **「一般」**（**「外観と言語」**）→ **「言語」** で **「日本語」**（または **「システム設定に従う」**）を選択します。

### 2. GitHub Releases の `.zip` パッケージから手動インポート

1. [Releases](https://github.com/hinatamaxxx/reims-go-lang-ja-jp/releases) から最新の `community.lang.ja-jp-<version>.zip` をダウンロードします。
2. Reims-Go の **「プラグイン」** 画面で **「ZIP を導入」**（英語 UI では **Import plugin**）をクリックし、ダウンロードした `.zip` ファイルを選択します。
3. インポート後に有効化し、**「環境設定」** → **「一般」**（**「外観と言語」**）→ **「言語」** で **「日本語」** に切り替えます。

## 検証・パッケージング

リポジトリ同梱の機械検証スクリプトと Reims-Go 公式 CLI を使用して、文字コード・ICU 構文・プレースホルダー整合性・用語統一・UI 幅予算・翻訳カバー率・静的セキュリティチェックを検証できます。

```powershell
python scripts/verify-locale.py
reims-go plugin locale check .
reims-go plugin doctor .
```

配布用 `.zip` の作成時は、`plugin.json`・`icon.svg`・`LICENSE`・`README.md`・`locales/*.json` のみをステージングしてから `reims-go plugin pack` を実行します（GitHub Actions のリリースワークフローで自動化されています）。

## 作者・ライセンス

- 開発者：ひなたMAX@hinatamaxxx
- ライセンス：[Apache License 2.0](LICENSE)

---

## English Summary

**Japanese Language Pack (`community.lang.ja-jp`)** is an L1 declarative localization plugin for [Reims-Go](https://github.com/Nwflower/Reims-Go) (`>=0.3.1` for `v1.1.0+`; use [v1.0.0](https://github.com/hinatamaxxx/reims-go-lang-ja-jp/releases/tag/v1.0.0) on `v0.3.0`).

- **Coverage by Reims-Go version**:
  - `Reims-Go main` (`de7f5ca3`, 2,232 keys): **2,232 / 2,232 (100%)** across all 7 canonical domains (`core`, `vm`, `wizard`, `settings`, `plugins`, `native`, `macosGlossary`), with `{shortcut}` adapted for both Windows (`Ctrl+Enter`) and macOS (`⌘↩`).
  - `Reims-Go v0.3.1` (current stable, 2,091 keys): **2,091 / 2,091 (100%)** with `{shortcut}` support.
  - `Reims-Go v0.3.0` (2,033 keys): `v1.1.0` requires `>=0.3.1` because `v0.3.0` does not interpolate `{shortcut}` in `SendTextDialog`; `v0.3.0` users can install the [v1.0.0 release](https://github.com/hinatamaxxx/reims-go-lang-ja-jp/releases/tag/v1.0.0) `.zip` manually.
- **Forward-compatible `pluginOverrides`**: On `Reims-Go v0.3.0`, localizes plugin names, descriptions, menus, views, panels, image sources, and plugin settings titles/descriptions. Overrides for theme names, `x-enumLabels`, and guest driver / runtime schemas (`builtin.driver.*`, `reims.driver.*`, `builtin.runtime.*`) are also bundled and automatically active on host builds supporting extended `pluginOverrides`.
- **Zero-code L1 package**: Distributed `.zip` archives contain only UTF-8 JSON translation catalogs, a monochrome SVG icon, license, and README.
- **Install**: Install directly from the Reims-Go Plugin Market (`Languages` category) or import the release `.zip` archive via **Plugins › Import plugin**.
- **Verify locally**:
  ```powershell
  python scripts/verify-locale.py
  reims-go plugin locale check .
  reims-go plugin doctor .
  ```
- **Author**: hinatamaxxx · **License**: [Apache-2.0](LICENSE)
