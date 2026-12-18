"""xtra catalog image: independent saved-page processing stage."""

from xtra.catalog.page_stage import make_command

main = make_command("image")

if __name__ == "__main__":
    main()
