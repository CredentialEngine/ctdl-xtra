"""xtra catalog markdown: independent saved-page processing stage."""

from xtra.catalog.page_stage import make_command

main = make_command("markdown")

if __name__ == "__main__":
    main()
