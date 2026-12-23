#!/bin/sh
set -e
# 1. Proposition de lancer gitlab-ci-local
printf "Lancer 'gitlab-ci-local' (stages lint et test) ? [Y/n] "
read -r rep_gitlab
case "$rep_gitlab" in
    [nN]|[nN][oO]|[nN][oO][nN])
        echo "-> Étape ignorée."
        ;;
    *)
        if command -v gitlab-ci-local >/dev/null 2>&1; then
            gitlab-ci-local --stage lint --stage test
        else
            echo "Erreur : 'gitlab-ci-local' n'est pas installé." >&2
            exit 1
        fi
        ;;
esac
