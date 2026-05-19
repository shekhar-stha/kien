#!/bin/bash
cd "$(dirname "$0")/thumbs" || exit 1
parallel_jobs=10
count=0
while IFS= read -r code; do
  [ -z "$code" ] && continue
  if [ -f "${code}.jpg" ] && [ -s "${code}.jpg" ]; then
    continue
  fi
  ( curl -sL -o "${code}.jpg" "https://www.instagram.com/p/${code}/media/?size=l" 2>/dev/null ) &
  count=$((count + 1))
  if [ $((count % parallel_jobs)) -eq 0 ]; then wait; fi
done < ../codes_partial.txt
wait
ls | wc -l
