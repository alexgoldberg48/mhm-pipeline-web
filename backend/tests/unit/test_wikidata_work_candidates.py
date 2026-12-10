"""Source-aware Wikidata work-candidate regression tests."""

from converter.wikidata.work_candidates import assess_work_candidate


def test_marc_245_title_is_accepted_as_main_work_evidence() -> None:
    decision = assess_work_candidate(
        "סדור מנהג קרפנטרץ לראש השנה",
        source_field="245",
        candidate_kind="marc_245_title",
    )
    assert decision.accepted
    assert decision.reason == "marc_245_title"


def test_marc_100_245_title_author_is_accepted() -> None:
    decision = assess_work_candidate(
        "אב הרחמים",
        source_field="100/245",
        candidate_kind="marc_title_author",
    )
    assert decision.accepted
    assert decision.reason == "marc_title_author"


def test_structured_500_named_work_is_accepted() -> None:
    decision = assess_work_candidate(
        "כוונות התפילה לכל השנה",
        source_field="500",
        candidate_kind="named_work",
    )
    assert decision.accepted
    assert decision.reason == "named_work_in_500"


def test_unstructured_500_fragment_is_rejected() -> None:
    decision = assess_work_candidate("מועדים", source_field="500")
    assert not decision.accepted
    assert decision.reason == "unstructured_500_note"


def test_folio_range_only_title_is_rejected() -> None:
    decision = assess_work_candidate(
        "([147]א-[154]א)", source_field="500", candidate_kind="named_work"
    )
    assert not decision.accepted
    assert decision.reason == "folio_range_title"


def test_person_genealogy_chain_in_500_is_rejected() -> None:
    decision = assess_work_candidate(
        'שמואל ב"ר בנבנשת בר שמואל ז"ל בן בנבנשת',
        source_field="500",
        candidate_kind="named_work",
    )
    assert not decision.accepted
    assert decision.reason == "person_name_not_work"


def test_work_title_with_author_genealogy_stays_accepted() -> None:
    decision = assess_work_candidate(
        "פרוש התורה ליפת בן עלי (במדבר)",
        source_field="500",
        candidate_kind="named_work",
    )
    assert decision.accepted
    assert decision.reason == "named_work_in_500"


def test_bibliographic_citation_is_rejected() -> None:
    decision = assess_work_candidate(
        "תשובות הרמבם, מהדורת פריימאן, ירושלים, סי' סז",
        source_field="500",
        candidate_kind="named_work",
    )
    assert not decision.accepted
    assert decision.reason == "bibliographic_fragment"


def test_latin_505_heading_requires_authority() -> None:
    decision = assess_work_candidate("Diodati Segre", source_field="505")
    assert not decision.accepted
    assert decision.reason == "latin_title_requires_authority"


def test_latin_title_with_known_qid_is_accepted() -> None:
    decision = assess_work_candidate(
        "Diodati Segre",
        source_field="505",
        known_qid="Q123",
    )
    assert decision.accepted
    assert decision.reason == "known_wikidata_work"


def test_unbalanced_parenthesis_is_removed_from_title() -> None:
    decision = assess_work_candidate("ספר הכונות (קטע", source_field="505")
    assert decision.accepted
    assert decision.title == "ספר הכונות"


def test_catalogue_prose_and_dedications_are_rejected() -> None:
    bad_titles = [
        "רק דפים אחדים מסוף החבור",
        "פחות מבנדפס",
        "מערב אירופה, מרכזה ומזרחה - פולין",
        "לכבוד מעלת השר החשמן מבריציו משבויה",
        'הר"ר יהודה סיני יצ"ו',
    ]
    for title in bad_titles:
        decision = assess_work_candidate(
            title,
            source_field="500",
            candidate_kind="named_work",
        )
        assert not decision.accepted, title
        assert decision.reason == "catalogue_prose"


def test_doubled_marc_quotes_preserve_hebrew_abbreviation_marks() -> None:
    for raw, expected in (
        ('""תרגום רס""ג לתורה""', 'תרגום רס"ג לתורה'),
        ('""פרוש רש""י""', 'פרוש רש"י'),
        ('""תשב""ץ""', 'תשב"ץ'),
        ('""מאמרי חז""ל""', 'מאמרי חז"ל'),
    ):
        decision = assess_work_candidate(raw, source_field="500", candidate_kind="named_work")
        assert decision.title == expected


def test_year_and_person_references_are_not_works() -> None:
    cases = {
        'שנת הת"ו': "year_not_work",
        'שנה זו שהיא שנת אתתקנ"ד': "year_not_work",
        "מהרב פנציירי": "person_reference_not_work",
        'ר\' יצחק בר מרדכי קמחי המכונה מאישטרי פיטיט דניאומש זצ"ל': "person_reference_not_work",
        'בער זצ"ל בעל מתנות כהונה': "person_reference_not_work",
        'והחכם ר\' יהודה אחי יצ"ו פי': "catalogue_prose",
        "בסוף התרגום הלטיני קולופון שבו מצוין תאריך ההעתקה 15 בנובמבר 1662": "catalogue_prose",
    }
    for title, reason in cases.items():
        decision = assess_work_candidate(title, source_field="500", candidate_kind="named_work")
        assert not decision.accepted, title
        assert decision.reason == reason, title


def test_works_with_years_honorifics_or_commentary_prefix_stay_accepted() -> None:
    titles = [
        'כרוניקה על גזירות תתנ"ו (קצור)',
        'תקנות פרובנס שנ"ו',
        'תוצאות חיים להה"ר משה נתן ז"ל',
        'פי\' מוהר"ר יעקב טעמרלי"ש ז"ל',
        'לשונות רש"י ז"ל אשר באו לידי ועיינתים כיד ה\' הטובה עלי',
        "בראשית רבה",
    ]
    for title in titles:
        decision = assess_work_candidate(title, source_field="500", candidate_kind="named_work")
        assert decision.accepted, (title, decision.reason)


def test_a_mentioned_work_is_not_a_contained_work() -> None:
    for title in ["נר לרגלי (מוזכר)", "זהר (מוזכר)", "ערמת חטים (נזכר)", "Zohar (mentioned)"]:
        for kwargs in ({"approved": True}, {"known_qid": "Q205388"}, {}):
            decision = assess_work_candidate(title, source_field="740", **kwargs)
            assert not decision.accepted, (title, kwargs)
            assert decision.reason == "mentioned_work_not_contained"


def test_excerpts_and_words_with_the_same_root_stay_works() -> None:
    titles = [
        "כנפי יונה (לקוטים)",
        "בית שמואל (קטע)",
        "ריכוז שמות החכמים הפיקטיביים שנזכרו בפרודיה",
    ]
    for title in titles:
        assert assess_work_candidate(title, source_field="740", approved=True).accepted, title


def test_a_catalogue_cross_reference_is_not_a_work() -> None:
    titles = [
        "ההוראות לתפילת שחרית שלפני פסוקי דזמרא; סדר המערכה, סדר קרבן התמיד ופרק איזהו מקומן"
        " כבר הועתק לעיל (דף 3ב-4א)",
        "סדר המערכה נעתק לעיל",
        "פרק שירה, ראה להלן",
        "תפלת הדרך עי' לעיל",
    ]
    for title in titles:
        for kwargs in ({"approved": True}, {"known_qid": "Q141990682"}, {}):
            decision = assess_work_candidate(title, source_field="500", **kwargs)
            assert not decision.accepted, (title, kwargs)
            assert decision.reason == "cross_reference_note"


def test_words_near_lail_without_a_reference_verb_stay_works() -> None:
    for title in ["פרוש על התורה לעיל ולמטה", "שיר הכבוד", "ספר הנזכרים"]:
        assert assess_work_candidate(title, source_field="740", approved=True).accepted, title
