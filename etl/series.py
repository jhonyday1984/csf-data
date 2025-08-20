import os, sys, json, time, psycopg2, requests

DB_URL = os.environ["DB_URL"]  # postgres://... (Supabase, sslmode=require)
SERIES = json.loads(os.environ.get("SERIES_JSON","[]"))  # [{"codigo":"F073.UF","url":"https://...","nombre":"UF","fuente":"BCCh","unidad":"CLP"}]

def fetch(url):
    r = requests.get(url, timeout=30, headers={"Accept":"application/json"})
    r.raise_for_status()
    return r.json()

def parse_observaciones(codigo, js):
    out = []
    for row in js.get("Observaciones", []):
        f = str(row.get("fecha"))[:10]
        v = float(str(row.get("valor")).replace(",", "."))
        out.append((codigo, f, v))
    return out

def upsert(conn, codigo, rows, meta):
    with conn.cursor() as cur:
        cur.execute("""
            insert into series_economicas(codigo, fuente, nombre, unidad)
            values (%s,%s,%s,%s)
            on conflict(codigo) do update set
                fuente=excluded.fuente,
                nombre=excluded.nombre,
                unidad=excluded.unidad;
        """, (codigo, meta.get("fuente","BCCh"), meta.get("nombre", codigo), meta.get("unidad","")))
        cur.executemany("""
            insert into observaciones(codigo, fecha, valor)
            values (%s,%s,%s)
            on conflict (codigo, fecha) do update set valor=excluded.valor;
        """, rows)

def main():
    if not SERIES:
        print("No SERIES_JSON provided"); sys.exit(1)
    with psycopg2.connect(DB_URL) as conn:
        for s in SERIES:
            js = fetch(s["url"])
            rows = parse_observaciones(s["codigo"], js)
            if rows:
                upsert(conn, s["codigo"], rows, s)
                print(f"✔ {s['codigo']}: {len(rows)} obs")
            time.sleep(1)

if __name__ == "__main__":
    main()
