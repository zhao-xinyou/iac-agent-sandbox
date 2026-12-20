# iac-agent-sandbox

AWSを中心としたInfrastructure as Code（IaC）のサンプルと検証コードを置くリポジトリです。

## 収録サンプル

| サンプル | 内容 |
| --- | --- |
| [Python CDKによる静的サイト](infra/aws/static-site-cdk-python/README.md) | 非公開S3をCloudFrontで配信し、必要に応じてACM、Route 53、GitHub Actions OIDCを組み合わせる構成 |

## リポジトリ構成

```text
.
├── infra/aws/static-site-cdk-python/  # AWS CDKアプリとサンプルサイト
└── .github/workflows/                 # synthとデプロイのGitHub Actions
```

## CI/CD

- `pull_request`では、AWS認証なしでCDKのCloudFormationテンプレートを生成します。
- `main`へのpushでは、設定済みのGitHub Actions OIDCロールを使ってインフラをデプロイし、`site/`のファイルをS3へ同期します。
- デプロイにはAWS側のOIDCプロバイダー、IAMロール、GitHub Actions変数の設定が必要です。詳しくはサンプルのREADMEを参照してください。

## はじめに

構成、必要なツール、ローカルデプロイ、OIDC設定、削除手順は、各サンプルのREADMEにまとめています。

## 免責事項

このリポジトリのコードとドキュメントは、学習・検証用に現状のまま提供しています。内容の正確性、特定の環境での動作、可用性、セキュリティ、AWS料金が発生しないことを保証するものではありません。AWSやGitHubの仕様・料金・制限は変更される可能性があります。

利用者自身の責任で、対象アカウント、IAM権限、デプロイ先、料金、データ保護、削除手順を確認してから使用してください。これらのコードを利用したことによって生じた損害や費用について、作者は責任を負いません。

## ライセンス

[LICENSE](LICENSE)を参照してください。
