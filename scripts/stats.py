"""Relatório do índice RAG."""
import psycopg2
import click
from tabulate import tabulate

from config.settings import settings


@click.command()
def main():
    conn = psycopg2.connect(settings.app_dsn)

    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM documents")
        total_docs = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM chunks")
        total_chunks = cur.fetchone()[0]

        cur.execute("SELECT subject, COUNT(*) as docs, SUM(total_pages) as pages FROM documents GROUP BY subject ORDER BY subject")
        by_subject = cur.fetchall()

        cur.execute("SELECT MIN(indexed_at), MAX(indexed_at) FROM documents")
        min_dt, max_dt = cur.fetchone()

    conn.close()

    print("\n" + "=" * 60)
    print("ÍNDICE RAG-FIAP — ESTATÍSTICAS")
    print("=" * 60)
    print(f"Total de documentos : {total_docs}")
    print(f"Total de chunks     : {total_chunks}")
    if min_dt:
        print(f"Primeiro indexado   : {min_dt.strftime('%Y-%m-%d %H:%M')}")
        print(f"Último indexado     : {max_dt.strftime('%Y-%m-%d %H:%M')}")

    if by_subject:
        print("\nPor disciplina/fase:")
        print(tabulate(by_subject, headers=["Fase/Disciplina", "Docs", "Páginas"]))


if __name__ == "__main__":
    main()
