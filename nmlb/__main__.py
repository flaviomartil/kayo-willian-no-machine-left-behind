import sys


def main():
    if sys.version_info < (3, 11):
        print(
            "Use Python 3.11+ or record the details manually on a phone.\n"
            "Use Python 3.11+ ou anote os dados manualmente no celular.",
            file=sys.stderr,
        )
        return 4
    from .cli import main as run

    return run()


if __name__ == "__main__":
    sys.exit(main())
