## Docker Compose

```bash
docker compose build --no-cache
docker compose up --detach
docker compose stop
docker compose down --rmi all --volumes
```

## PostgreSQL

```bash
dump="/backups/books_$(date +%Y%m%d_%H%M%S).dump"
pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$dump"

dump="/backups/books_20261220_120000.dump"
pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --single-transaction "$dump"
```

## Git

```bash
git remote -v
git remote set-url origin https://lazy-skunk@github.com/lazy-skunk/local-bookshelf.git
```

## GitHub

```bash
gh repo edit --delete-branch-on-merge --enable-auto-merge
gh ruleset list
gh api -X POST repos/lazy-skunk/local-bookshelf/rulesets --input .github/protect-main.json
gh api -X PUT repos/lazy-skunk/local-bookshelf/rulesets/28285637 --input .github/protect-main.json
```
