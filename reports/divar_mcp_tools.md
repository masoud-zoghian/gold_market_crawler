# Divar MCP - Available Tools Report

## 1. Connection Information

| Item | Value |
|---|---|
| Server URL | `https://divar-mcp.mmdju2.workers.dev/mcp` |
| Connection status | SUCCESS |
| Available tools | 7 |
| Generated at | 2026-12-19 18:25:32 |

---

## 2. Tools Overview

| No. | Tool Name | Description |
|---:|---|---|
| 1 | `divar_suggest` | Turn vague wording into real Divar search terms: any of Divar's 236 categories (10 top-level ones in 'verticals'), any of its 1177 cities and that city's neighbourhoods. Call this first when the wording is vague instead of guessing an id - search_ads refuses an unknown city and names an unknown category in filters_not_applied. Also lists category_filters: the search_ads parameter names each category honours beyond the universal ones (query, city, price, districts, only_photo, pages). Next step: pass the slug and city id to search_ads. |
| 2 | `search_ads` | Search Divar classifieds: free text plus city/cities, category, district ids, price range (Toman), photo/video, sort, exchange and seller filters. Returns compact cards (token, title, price, district, badges, has_video, url) - never full pages. Prices are Toman; negotiable ads have price_toman null; a placeholder price (e.g. "۱,۰۰۰ تومان") is labelled price_is_placeholder with price_note and price_reading. brand_model narrows cars/phones to an exact model ('audi q4', 'galaxy s24'). Home filters cover the rent leaves and sale leaves where each leaf carries them: size everywhere, rent adds deposit/credit and rent, sale adds price per square metre; rooms, seller_type, amenities and building facts appear only on the leaves category_filters lists. deed_type is apartment-sell/house-villa-sell only. Cars add mileage, body_type, fuel, gearbox, colour and condition facts. Phones add condition, storage, RAM, colour, SIM, instalment and originality; tablets take condition, seller_type, exchange and sort (phones also do). Anything a category cannot carry is named in filters_not_applied. Use '-sell' slugs for purchases ('apartment-sale' folds to 'apartment-sell'); sort/exchange/seller_type need a category whose leaf carries them. Use this to browse; for 'best X under Y' use find_best_value, to judge one ad's price use market_price. |
| 3 | `ad_details` | Everything about one ad: price, description, specs, photos, tags and map location, plus the facts that decide whether it is still worth chasing - expires_at (when Divar takes it down), chat_enabled (can the seller be messaged at all) and seller_type (private seller or store, with business_token for a store). The full lane also mines caption_specs from the free-text caption. Give it the token from search results (or the letters after divar.ir/v/). Never returns phone numbers - those need the seller's own login on divar.ir. For several ads at once use get_ads_batch, and to judge one ad's price against the market use market_price. |
| 4 | `get_ads_batch` | Cards for up to 10 ad tokens in one call - build a shortlist from search, then hand 2-5 of them to compare_ads. Each card carries what decides whether an ad is still chaseable: expires_at, chat_enabled and seller_type (with business_token when the seller is a business, since that ref - not the label - is what proves it), plus a rental's deposit_toman and shared_housing when the title says it is a room share. Sold/dead tokens are reported, not dropped. |
| 5 | `compare_ads` | Compare 2-5 ads side by side: price spread, specs and what actually differs. Identical attributes are dropped - they do not help anyone choose. The median reported here is the middle of these few ads only - to place one ad against a real market sample, use market_price. |
| 6 | `find_best_value` | Answer "what is the best X I can buy under Y Toman?". Walks search pages until the budget is exhausted, keeps what fits, then orders them by what the budget actually reaches: the strongest honest asking price first. Asks fall into price bands 10% of the market median wide - the market's own scale decides those bands, not your round number - and inside one the chaseable listing (photos, chat, a private seller) beats a one-photo store ad parked at the cap. `cheapest_toman` still names the floor of the same pool (the cheap end stays one field away), and `market_scale.view_used` names which reading its scale is. One extra page of the same search WITHOUT the price cap is fetched as a scale (`market_scale`): it is what separates an asking price from a placeholder (the cheapest pages are full of "۱,۰۰۰ تومان" ads that mean نقد و اقساط). Those ads are kept and labelled (`price_is_placeholder` / `price_note`) rather than hidden, but they rank after honestly priced picks, never set `cheapest_toman`, and when no pick carries a real ask `budget_note` says so. For cars and homes: compare the specs yourself, prices are negotiable. This answers 'what can I buy'; market_price answers 'is this price normal'. |
| 7 | `market_price` | Answer "is this price normal?" against live comparable ads: reports the median, the interquartile range and where one ad sits as a percentile, with a plain verdict (below_median / around_median / above_median). Pass a 'token' to price a specific ad - its own category and city seed the comparison, and its title is tried as the comparison term first. Or pass 'category' (+ optional query/brand_model/city) to ask about a market instead of an ad. This is NOT Divar's کارنامه appraisal - it is the median of the ads this call fetched, so the response always states the sample size, the exclusions and what it does not control for: placeholder prices (sample_ads_placeholder_prices) and rent-search room shares (sample_ads_shared_housing) - a room's price is not a flat's rent. sample_views publishes the same pool under every cut it made, sample_view_used names the reading above, and left_out_ads counts each cut - which reading to act on is your call. Prices are Toman. To shop within a budget use find_best_value; to browse or filter listings use search_ads. |

---

## 3. Detailed Tool Documentation

### 1. `divar_suggest`

**Description:**

Turn vague wording into real Divar search terms: any of Divar's 236 categories (10 top-level ones in 'verticals'), any of its 1177 cities and that city's neighbourhoods. Call this first when the wording is vague instead of guessing an id - search_ads refuses an unknown city and names an unknown category in filters_not_applied. Also lists category_filters: the search_ads parameter names each category honours beyond the universal ones (query, city, price, districts, only_photo, pages). Next step: pass the slug and city id to search_ads.

#### Input Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `query` | string | Yes | What the user typed. |
| `city` | string | No | City name or id. Default tehran. |

**Required fields:**

- `query`

---

### 2. `search_ads`

**Description:**

Search Divar classifieds: free text plus city/cities, category, district ids, price range (Toman), photo/video, sort, exchange and seller filters. Returns compact cards (token, title, price, district, badges, has_video, url) - never full pages. Prices are Toman; negotiable ads have price_toman null; a placeholder price (e.g. "۱,۰۰۰ تومان") is labelled price_is_placeholder with price_note and price_reading. brand_model narrows cars/phones to an exact model ('audi q4', 'galaxy s24'). Home filters cover the rent leaves and sale leaves where each leaf carries them: size everywhere, rent adds deposit/credit and rent, sale adds price per square metre; rooms, seller_type, amenities and building facts appear only on the leaves category_filters lists. deed_type is apartment-sell/house-villa-sell only. Cars add mileage, body_type, fuel, gearbox, colour and condition facts. Phones add condition, storage, RAM, colour, SIM, instalment and originality; tablets take condition, seller_type, exchange and sort (phones also do). Anything a category cannot carry is named in filters_not_applied. Use '-sell' slugs for purchases ('apartment-sale' folds to 'apartment-sell'); sort/exchange/seller_type need a category whose leaf carries them. Use this to browse; for 'best X under Y' use find_best_value, to judge one ad's price use market_price.

#### Input Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `query` | string | No | Free-text search, Persian or English. |
| `city` | string | No | City name or id. Default tehran. Accepts several via 'cities'. |
| `cities` | array[string] | No | Up to 5 cities at once, names or ids. Combined with 'city'. |
| `category` | string | No | Category slug, e.g. 'cars', 'apartment-rent', 'mobile-phones'. |
| `brand_model` | string | No | Exact model for cars/phones, e.g. 'audi q4', 'galaxy s24'. Resolved to Divar's model list; falls back to text search when unknown. |
| `districts` | array[string] | No | District ids from divar_suggest, e.g. ['68']. |
| `min_price_toman` | number | No | Price floor in Toman (not Rial). Ads with no price never pass a price filter. |
| `max_price_toman` | number | No | Price ceiling in Toman (not Rial). Ads with no price never pass a price filter. |
| `only_photo` | boolean | No | Only ads with real photos of the item. |
| `only_video` | boolean | No | Only ads with a video (client-side filter on the fetched page). |
| `sort` | string (values: newest, cheapest, most_expensive) | No | Upstream result order. Needs a category: Divar only sorts inside one. Default: Divar relevance. |
| `exchange` | string (values: only_exchanges, exclude_exchanges) | No | Keep or drop exchange ads. Needs a category with an exchange filter (goods, electronics, cars). |
| `seller_type` | string (values: personal, shop, marketplace, real-estate-business) | No | personal (private) or shop (store; 'marketplace' is the same thing upstream, and on cars it means نمایشگاه). Real-estate leaves use personal or real-estate-business instead. A value the leaf does not carry is reported in filters_not_applied. |
| `min_mileage_km` | number | No | cars only: minimum mileage in km. |
| `max_mileage_km` | number | No | cars only: maximum mileage in km. |
| `condition` | string (values: new, like-new, used, repair-needed) | No | mobile-phones and mobile-tablet only: new, like-new, used or repair-needed. |
| `min_storage_gb` | number | No | mobile-phones only: minimum storage in GB. |
| `max_storage_gb` | number | No | mobile-phones only: maximum storage in GB. |
| `min_ram_gb` | number | No | mobile-phones only: minimum RAM in GB. |
| `max_ram_gb` | number | No | mobile-phones only: maximum RAM in GB. |
| `color` | string | No | mobile-phones and cars: Persian colour name (e.g. سفید, مشکی). Resolved against the site's colour list; an unknown value is disclosed, never sent. |
| `sim_slots` | string (values: 1, 2, 3+) | No | mobile-phones only: SIM count. |
| `installment` | boolean | No | Cars and phones (light, mobile-phones): installment sale (نقد و اقساط). |
| `originality` | string | No | mobile-phones only: brand originality - 'اصل'/'original' or 'غیر اصل'/'fake'. |
| `min_size_sqm` | number | No | Home and property leaves (apartment-rent, house-villa-rent, office-rent, shop-rent, commercial-rent, industry-agriculture-business-rent, residential-rent, apartment-sell, house-villa-sell, residential-sell, commercial-sell, office-sell, shop-sell, plot-old, industry-agriculture-business-sell): minimum area in sqm. |
| `max_size_sqm` | number | No | Home and property leaves (apartment-rent, house-villa-rent, office-rent, shop-rent, commercial-rent, industry-agriculture-business-rent, residential-rent, apartment-sell, house-villa-sell, residential-sell, commercial-sell, office-sell, shop-sell, plot-old, industry-agriculture-business-sell): maximum area in sqm. |
| `rooms` | array[string] | No | Leaves (apartment-rent, house-villa-rent, office-rent, industry-agriculture-business-rent, residential-rent, apartment-sell, house-villa-sell, office-sell, shop-sell, industry-agriculture-business-sell): room-count words in Persian, e.g. ["دو","سه"]. |
| `min_credit_toman` | number | No | Rent leaves (apartment-rent, house-villa-rent, office-rent, shop-rent, commercial-rent, industry-agriculture-business-rent, residential-rent): minimum deposit (rahn) in Toman. |
| `max_credit_toman` | number | No | Rent leaves (apartment-rent, house-villa-rent, office-rent, shop-rent, commercial-rent, industry-agriculture-business-rent, residential-rent): maximum deposit (rahn) in Toman. |
| `min_rent_toman` | number | No | Rent leaves (apartment-rent, house-villa-rent, office-rent, shop-rent, commercial-rent, industry-agriculture-business-rent, residential-rent): minimum monthly rent in Toman. |
| `max_rent_toman` | number | No | Rent leaves (apartment-rent, house-villa-rent, office-rent, shop-rent, commercial-rent, industry-agriculture-business-rent, residential-rent): maximum monthly rent in Toman. |
| `min_price_per_sqm_toman` | number | No | Sale leaves (apartment-sell, house-villa-sell, residential-sell, commercial-sell, office-sell, shop-sell, plot-old, industry-agriculture-business-sell): minimum price per square metre in Toman (قیمت هر متر). |
| `max_price_per_sqm_toman` | number | No | Sale leaves (apartment-sell, house-villa-sell, residential-sell, commercial-sell, office-sell, shop-sell, plot-old, industry-agriculture-business-sell): maximum price per square metre in Toman (قیمت هر متر). |
| `deed_type` | array[string] | No | apartment-sell and house-villa-sell: deed type - 'تک‌برگ'/'single_page', 'منگوله‌دار'/'multi_page', 'قول‌نامه‌ای'/'written_agreement', 'سایر'/'other'. |
| `parking` | boolean | No | Leaves (apartment-rent, house-villa-rent, office-rent, residential-rent, apartment-sell, house-villa-sell, residential-sell, office-sell): must have parking. |
| `elevator` | boolean | No | Leaves (apartment-rent, office-rent, apartment-sell, office-sell): must have elevator. |
| `warehouse` | boolean | No | Leaves (apartment-rent, house-villa-rent, office-rent, residential-rent, apartment-sell, house-villa-sell, residential-sell, office-sell): must have storage. |
| `balcony` | boolean | No | Leaves (apartment-rent, house-villa-rent, residential-rent, apartment-sell, house-villa-sell, residential-sell): must have balcony. |
| `min_building_age_years` | number | No | Leaves (apartment-rent, house-villa-rent, office-rent, industry-agriculture-business-rent, apartment-sell, house-villa-sell, office-sell, shop-sell, industry-agriculture-business-sell): building age in years, minimum (سن بنا). |
| `max_building_age_years` | number | No | Leaves (apartment-rent, house-villa-rent, office-rent, industry-agriculture-business-rent, apartment-sell, house-villa-sell, office-sell, shop-sell, industry-agriculture-business-sell): building age in years, maximum. |
| `min_floor` | number | No | Leaves (apartment-rent, office-rent, apartment-sell, office-sell): the unit's floor, minimum (negative = basement). |
| `max_floor` | number | No | Leaves (apartment-rent, office-rent, apartment-sell, office-sell): the unit's floor, maximum (negative = basement). |
| `min_building_floors` | number | No | Leaves (apartment-rent, apartment-sell): floors in the building, minimum. |
| `max_building_floors` | number | No | Leaves (apartment-rent, apartment-sell): floors in the building, maximum. |
| `min_units_per_floor` | number | No | Leaves (apartment-rent, apartment-sell): flats per floor, minimum. |
| `max_units_per_floor` | number | No | Leaves (apartment-rent, apartment-sell): flats per floor, maximum. |
| `rebuilt` | boolean | No | Leaves (apartment-rent, house-villa-rent, apartment-sell, house-villa-sell): only renovated units (بازسازی‌شده). |
| `toilet` | string | No | Leaves (apartment-rent, house-villa-rent, apartment-sell, house-villa-sell): 'ایرانی' / 'فرنگی' / 'ایرانی و فرنگی' (or squat/seat/squat_seat). |
| `building_direction` | array[string] | No | Leaves (apartment-rent, house-villa-rent, apartment-sell, house-villa-sell): ['شمالی','جنوبی','شرقی','غربی'] (north/south/east/west). |
| `cooling_system` | array[string] | No | Leaves (apartment-rent, house-villa-rent, apartment-sell, house-villa-sell): any of کولر گازی, کولر آبی, داکت اسپلیت, اسپلیت, فن کوئل. |
| `heating_system` | array[string] | No | Leaves (apartment-rent, house-villa-rent, apartment-sell, house-villa-sell): any of بخاری, شوفاژ, فن کوئل, از کف, داکت اسپلیت, اسپلیت, شومینه. |
| `floor_type` | array[string] | No | Leaves (apartment-rent, house-villa-rent, apartment-sell, house-villa-sell): any of سرامیک, پارکت چوب, پارکت لمینت, سنگ, کف‌پوش PVC, موکت, موزائیک. |
| `warm_water_provider` | array[string] | No | Leaves (apartment-rent, house-villa-rent, apartment-sell, house-villa-sell): any of پکیج, آبگرم‌کن, موتورخانه. |
| `fuel_type` | array[string] | No | cars (light): any of بنزین, گازوئیل, برقی, هیبرید, پلاگین هیبرید, دوگانه‌سوز شرکتی, دوگانه‌سوز دستی. |
| `body_type` | array[string] | No | cars (light): Persian or English body type - سدان, هاچ بک, شاسی بلند, کوپه, وانت, ون, استیشن (sedan/hatchback/suv/coupe/pickup/van/wagon/...). |
| `gearbox` | string | No | cars (light): 'دنده‌ای' or 'اتوماتیک' (manual/automatic). |
| `chassis_status` | string | No | cars (light): e.g. 'هر دو سالم و پلمب', 'جلو رنگ‌شده', 'هردو ضربه‌خورده' (see the options error for the full list). |
| `motor_status` | string | No | cars (light): 'سالم', 'نیاز به تعمیر' or 'تعویض شده' (healthy/needs-repair/replaced). |
| `body_status` | array[string] | No | cars (light): any of سالم و بی‌خط و خش, خط و خش جزیی, تمام‌رنگ, تصادفی, اوراقی ... |
| `brand_model_manufacturer_origin` | array[string] | No | cars (light): ['داخلی'] or ['وارداتی'] or ['مونتاژ'] (domestic/foreign/assembly). |
| `min_insurance_months` | number | No | cars (light): third-party insurance months left, minimum. |
| `max_insurance_months` | number | No | cars (light): third-party insurance months left, maximum. |
| `min_model_year` | number | No | cars (light): model/production year, minimum (e.g. 1402, Persian calendar). |
| `max_model_year` | number | No | cars (light): model/production year, maximum (e.g. 1403). |
| `limit` | number | No | How many cards (default 10, max 30). |
| `page` | number | No | 1-based page (24 ads each, 1..50; higher is clamped and disclosed). Page 2+ walks the earlier pages internally because Divar needs the previous page's continuation data - so deeper pages cost extra requests. |
| `pages` | number | No | How many pages of 24 to search through and merge into one answer (default 1, max 5) - use this instead of repeating page+1 calls when you want to see more of a search. Divar serves page N only through the continuation data of pages 1..N-1, so this walks them (at most 5 new upstream fetches per call; pages already fetched are cached and free) and returns the union, deduplicated by token. Mutually exclusive with 'page' above 1. |

**Required fields:**

- None

---

### 3. `ad_details`

**Description:**

Everything about one ad: price, description, specs, photos, tags and map location, plus the facts that decide whether it is still worth chasing - expires_at (when Divar takes it down), chat_enabled (can the seller be messaged at all) and seller_type (private seller or store, with business_token for a store). The full lane also mines caption_specs from the free-text caption. Give it the token from search results (or the letters after divar.ir/v/). Never returns phone numbers - those need the seller's own login on divar.ir. For several ads at once use get_ads_batch, and to judge one ad's price against the market use market_price.

#### Input Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `token` | string | Yes | Ad token, e.g. 'gaqahlP2'. |
| `detail` | string (values: compact, full) | No | compact = decision facts only: price (and deposit for a rental, with deposit_is_placeholder when that number is fake), city, expires_at, who is selling (seller_type, business_token, has_chat) and url (default full). |

**Required fields:**

- `token`

---

### 4. `get_ads_batch`

**Description:**

Cards for up to 10 ad tokens in one call - build a shortlist from search, then hand 2-5 of them to compare_ads. Each card carries what decides whether an ad is still chaseable: expires_at, chat_enabled and seller_type (with business_token when the seller is a business, since that ref - not the label - is what proves it), plus a rental's deposit_toman and shared_housing when the title says it is a room share. Sold/dead tokens are reported, not dropped.

#### Input Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `tokens` | array[string] | Yes | Up to 10 ad tokens. |

**Required fields:**

- `tokens`

---

### 5. `compare_ads`

**Description:**

Compare 2-5 ads side by side: price spread, specs and what actually differs. Identical attributes are dropped - they do not help anyone choose. The median reported here is the middle of these few ads only - to place one ad against a real market sample, use market_price.

#### Input Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `tokens` | array[string] | Yes | 2 to 5 ad tokens. |

**Required fields:**

- `tokens`

---

### 6. `find_best_value`

**Description:**

Answer "what is the best X I can buy under Y Toman?". Walks search pages until the budget is exhausted, keeps what fits, then orders them by what the budget actually reaches: the strongest honest asking price first. Asks fall into price bands 10% of the market median wide - the market's own scale decides those bands, not your round number - and inside one the chaseable listing (photos, chat, a private seller) beats a one-photo store ad parked at the cap. `cheapest_toman` still names the floor of the same pool (the cheap end stays one field away), and `market_scale.view_used` names which reading its scale is. One extra page of the same search WITHOUT the price cap is fetched as a scale (`market_scale`): it is what separates an asking price from a placeholder (the cheapest pages are full of "۱,۰۰۰ تومان" ads that mean نقد و اقساط). Those ads are kept and labelled (`price_is_placeholder` / `price_note`) rather than hidden, but they rank after honestly priced picks, never set `cheapest_toman`, and when no pick carries a real ask `budget_note` says so. For cars and homes: compare the specs yourself, prices are negotiable. This answers 'what can I buy'; market_price answers 'is this price normal'.

#### Input Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `query` | string | Yes | What to shop for, e.g. 'pride', 'two-bedroom apartment' (Persian also works). |
| `budget_toman` | number | Yes | Maximum price in Toman. |
| `city` | string | No | City name or id. Default tehran. Accepts several via 'cities'. |
| `cities` | array[string] | No | Up to 5 cities at once, names or ids. Combined with 'city'. |
| `category` | string | No | Category slug to narrow the hunt. |
| `limit` | number | No | How many picks (default 3, max 10). |
| `include_negotiable` | boolean | No | Also surface 'توافقی' (negotiable) ads. They rank last with price_toman null (default false). |

**Required fields:**

- `query`
- `budget_toman`

---

### 7. `market_price`

**Description:**

Answer "is this price normal?" against live comparable ads: reports the median, the interquartile range and where one ad sits as a percentile, with a plain verdict (below_median / around_median / above_median). Pass a 'token' to price a specific ad - its own category and city seed the comparison, and its title is tried as the comparison term first. Or pass 'category' (+ optional query/brand_model/city) to ask about a market instead of an ad. This is NOT Divar's کارنامه appraisal - it is the median of the ads this call fetched, so the response always states the sample size, the exclusions and what it does not control for: placeholder prices (sample_ads_placeholder_prices) and rent-search room shares (sample_ads_shared_housing) - a room's price is not a flat's rent. sample_views publishes the same pool under every cut it made, sample_view_used names the reading above, and left_out_ads counts each cut - which reading to act on is your call. Prices are Toman. To shop within a budget use find_best_value; to browse or filter listings use search_ads.

#### Input Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `token` | string | No | Ad token to price, e.g. 'gaqahlP2'. Its category, city and title seed the comparison. |
| `category` | string | No | Category slug to compare within. Required when no token is given. |
| `city` | string | No | City name or id. Defaults to the ad's own city, else tehran. |
| `cities` | array[string] | No | Up to 5 cities to sample from, names or ids. |
| `query` | string | No | Free-text comparison term, e.g. 'pride 131'. Overrides the ad's own title as the comparison term. |
| `brand_model` | string | No | Cars/phones: exact model to compare against, e.g. 'audi q4'. Resolved against Divar's model list; an unknown model is reported, never guessed. |
| `max_sample` | number | No | Target number of priced comparables to collect (default 48, max 96, across at most 4 pages; the last page can overshoot). More sample = more upstream pages. |

**Required fields:**

- None

---

## 4. General Notes

- This report documents the tools discovered from the MCP server.
- Tool descriptions and parameter schemas are taken from the server response.
- Required parameters are distinguished from optional parameters.
- This test only initialized the connection and listed available tools.
- No advertisement search or modification was performed.

## 5. Test Result

**Status: SUCCESS**

Successfully discovered 7 tools from Divar MCP.
