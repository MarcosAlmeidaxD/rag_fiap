"""Entry point para ingestão dos PDFs."""
import logging
import sys
import time
from pathlib import Path

import click
from tabulate import tabulate

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@click.command()
@click.option("--folder", required=True, type=click.Path(exists=True), help="Pasta com PDFs/MDs")
@click.option("--course", default="FIAP", show_default=True, help="Nome do curso")
def main(folder: str, course: str):
    from ingestion.pipeline import run_pipeline

    folder_path = Path(folder)
    click.echo(f"Iniciando ingestão de: {folder_path} (course={course})")
    t0 = time.time()

    stats_list = run_pipeline(folder_path, course)

    elapsed = time.time() - t0
    indexed = [s for s in stats_list if s["status"] == "indexed"]
    skipped = [s for s in stats_list if s["status"] in ("skipped", "already_indexed")]
    failed = [s for s in stats_list if s["status"] in ("error", "validation_failed", "no_text")]

    total_chunks = sum(s["chunks"] for s in indexed)

    click.echo("\n" + "=" * 60)
    click.echo(f"RELATÓRIO DE INGESTÃO — {time.strftime('%Y-%m-%d %H:%M:%S')}")
    click.echo("=" * 60)
    click.echo(f"Documentos indexados : {len(indexed)}")
    click.echo(f"Chunks gerados       : {total_chunks}")
    click.echo(f"Ignorados/duplicados : {len(skipped)}")
    click.echo(f"Falhas               : {len(failed)}")
    click.echo(f"Tempo total          : {elapsed:.1f}s")

    if failed:
        click.echo("\nFalhas:")
        rows = [(s["file"], s["status"], s["error"][:80]) for s in failed]
        click.echo(tabulate(rows, headers=["arquivo", "status", "erro"]))

    if indexed:
        click.echo("\nIndexados:")
        rows = [(s["file"], s["chunks"], s["pages"]) for s in indexed[:20]]
        click.echo(tabulate(rows, headers=["arquivo", "chunks", "páginas"]))
        if len(indexed) > 20:
            click.echo(f"  ... e mais {len(indexed) - 20} documentos")

    sys.exit(0)


if __name__ == "__main__":
    main()
