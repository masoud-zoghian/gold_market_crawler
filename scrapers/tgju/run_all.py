from price_scraper import main as run_price_scraper
from faq_scraper import main as run_faq_scraper
from currency_faq_scraper import main as run_currency_faq_scraper

def main():
    results = {
        "prices": False,
        "gold_faq": False,
        "currency_faq": False
    }

    # ----------------------------------------------
    # Step 1: Fetch prices from ArzDigital
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("STEP 1: FETCHING PRICES FROM ARZDIGITAL")
    print("=" * 50)

    try:
        run_price_scraper()
        results["prices"] = True

    except Exception as error:
        print("\nPRICE SCRAPER FAILED!")
        print("Error:", error)

    # ----------------------------------------------
    # Step 2: Extract Gold FAQ from TGJU
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("STEP 2: EXTRACTING GOLD FAQ FROM TGJU")
    print("=" * 50)

    try:
        run_faq_scraper()
        results["gold_faq"] = True

    except Exception as error:
        print("\nGOLD FAQ SCRAPER FAILED!")
        print("Error:", error)

    # ----------------------------------------------
    # Step 3: Extract Currency FAQ from TGJU
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("STEP 3: EXTRACTING CURRENCY FAQ FROM TGJU")
    print("=" * 50)

    try:
        run_currency_faq_scraper()
        results["currency_faq"] = True

    except Exception as error:
        print("\nCURRENCY FAQ SCRAPER FAILED!")
        print("Error:", error)

    # ----------------------------------------------
    # Final Report
    # ----------------------------------------------

    print("\n" + "=" * 50)
    print("FINAL SCRAPING REPORT")
    print("=" * 50)

    print(
        "ArzDigital Prices:",
        "SUCCESS" if results["prices"] else "FAILED"
    )

    print(
        "TGJU Gold FAQ:",
        "SUCCESS" if results["gold_faq"] else "FAILED"
    )

    print(
        "TGJU Currency FAQ:",
        "SUCCESS" if results["currency_faq"] else "FAILED"
    )

    if all(results.values()):
        print("\nALL SCRAPING TASKS COMPLETED SUCCESSFULLY!")

    else:
        print("\nSOME SCRAPING TASKS FAILED!")


if __name__ == "__main__":
    main()
