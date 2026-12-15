# Diagnostika chyb

Oba soubory zapisuje Django. Výchozí adresář je `backend/logs`, v Dockeru `/app/logs`. Proměnná `LOG_DIR` nastaví jiný adresář i pro stávající e-mailový log. Při nasazení používejte zapisovatelný trvalý svazek mimo veřejně dostupné soubory. Bez něj se při nahrazení kontejneru historie ztratí. Backend potřebuje aktualizované závislosti z `requirements.txt`. Databázová migrace není potřeba.

- `backend.log` eviduje HTTP chyby Django, metodu, název routy, dostupné validační kódy a u výjimek ve view také typ a místa v kódu.
- `frontend.log` obsahuje neúspěšné operace RTK Query, načítání překladů, selhání editoru a nezachycené chyby JavaScriptu a Promise. Hlášení posílá prohlížeč přes `POST /editorial_system/frontend-errors/`. Proxy musí předávat tuto cestu a hlavičku odpovědi `X-Request-ID`. Klientské záznamy jsou nedůvěryhodné. Při výpadku spojení zůstane hlášení jen v konzoli prohlížeče.

Každý řádek je JSON s časem v UTC. Při prvním zápisu po půlnoci UTC nebo po dosažení 5 MiB se vytvoří archiv. Pro každý soubor zůstává nejvýše sedm archivů. Při malém provozu můžou pokrývat delší období než týden.

## Dohledání chyby editoru

V adresáři backendu nahraďte ukázkové ID číslem z hlášky v editoru.

```sh
grep -F '0123456789abcdef' logs/frontend.log* logs/backend.log*
tail -f logs/frontend.log logs/backend.log
```

U odpovědi Django se stejným ID najdete v obou souborech klientskou operaci a výsledek požadavku. Například `fields.lang = required` znamená chybějící jazyk. Při chybě před odesláním požadavku nebo při odpovědi samotné proxy nemusí v backendu odpovídající řádek existovat. Když prohlížeč neposílá záznamy, ověřte v síťovém panelu stav 204 u požadavku na frontend-errors. Platí limit 20 hlášení za minutu z jedné stránky a 30 za minutu na IP v rámci procesu se standardní lokální cache.
