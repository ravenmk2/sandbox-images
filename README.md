# Sandbox Images

## GHCR cleanup

[Cleanup images](.github/workflows/cleanup-images.yml) runs every Sunday at
04:17 Asia/Shanghai on the default branch. It manages only `sandbox-dev-env-aio`,
`sandbox-node` and `sandbox-python`. The repository needs Admin access to each
package under **Package settings → Manage Actions access**.

The workflow keeps tagged versions, versions updated in the last seven days
and all manifests they reference. Give historical images a tag if you rely on
them by digest. The registry cannot see references in external deployments.

To preview, select **Actions → Cleanup images → Run workflow** on the default
branch and leave `dry_run` checked. The job summary lists candidates and the
logs explain which versions were kept. Uncheck `dry_run` to delete candidates
manually. Scheduled runs delete automatically.

Run the offline tests with `python3 -B -m unittest discover -s .github/scripts`
using Python 3.11 or later.
