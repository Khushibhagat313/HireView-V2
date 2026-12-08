from src.db.store import (
    add_candidate,
    add_resume,
    add_resume_embedding,
    delete_resume,
    get_candidate,
    get_resume,
    get_resume_embeddings,
    save_ingested_resume,
    search_by_vector,
)


def test_insert_and_read_back(make_company):
    company = make_company("Pytest Co")
    candidate = add_candidate(company.id, "Test Candidate", "testcand@example.com")
    resume = add_resume(company.id, candidate.id, {"source": "upload", "skills_text": "Python"})
    embedding = add_resume_embedding(company.id, resume.id, "skills", [0.0] * 384)

    assert resume.company_id == company.id
    assert embedding.resume_id == resume.id


def test_cascade_delete(make_company):
    company = make_company("Pytest Co 2")
    candidate = add_candidate(company.id, "Cascade Candidate", "cascade@example.com")
    resume = add_resume(company.id, candidate.id, {"source": "upload"})
    add_resume_embedding(company.id, resume.id, "skills", [0.0] * 384)

    delete_resume(company.id, resume.id)

    assert get_resume(company.id, resume.id) is None
    assert get_resume_embeddings(company.id, resume.id) == []

def test_tenant_isolation(make_company):
    company_a = make_company("Company A")
    company_b = make_company("Company B")
    candidate_a = add_candidate(company_a.id, "Candidate A", "a@example.com")
    resume_a = add_resume(company_a.id, candidate_a.id, {"source": "upload"})

    assert get_resume(company_b.id, resume_a.id) is None
    assert get_resume(company_a.id, resume_a.id) is not None  

def test_same_email_two_companies(make_company):
    company_a = make_company("Company C")
    company_b = make_company("Company D")

    candidate_a = add_candidate(company_a.id, "Same Name", "same@example.com")
    candidate_b = add_candidate(company_b.id, "Same Name", "same@example.com")

    assert candidate_a.id != candidate_b.id
    assert candidate_a.company_id != candidate_b.company_id


def test_deleting_last_resume_removes_the_candidate(make_company):
    company = make_company("Pytest Co 3")
    candidate = add_candidate(company.id, "Two Versions", "two@example.com")
    old = add_resume(company.id, candidate.id, {"source": "upload"})
    new = add_resume(company.id, candidate.id, {"source": "upload"})

    delete_resume(company.id, old.id)
    assert get_candidate(company.id, candidate.id) is not None  # still has a resume

    delete_resume(company.id, new.id)
    assert get_candidate(company.id, candidate.id) is None


def test_reupload_matches_email_regardless_of_case(make_company):
    company = make_company("Pytest Co 4")
    empty = dict(embeddings=[], certifications=[], links=[], work_experience=[])
    first = save_ingested_resume(company.id, {"name": "Priya", "email": "Priya@Example.com"}, {"source": "upload"}, **empty)
    second = save_ingested_resume(company.id, {"name": "Priya", "email": "priya@example.com"}, {"source": "upload"}, **empty)

    assert get_resume(company.id, first).candidate_id == get_resume(company.id, second).candidate_id

def test_search_by_vector_prefilters_min_years_before_limit(make_company):
    company = make_company("SQL Filter Years Co")
    cand = add_candidate(company.id, "Cand", "cand@example.com")
    junior = add_resume(company.id, cand.id, {"source": "upload", "years_experience": 1.0})
    senior = add_resume(company.id, cand.id, {"source": "upload", "years_experience": 5.0})

    close_vec = [1.0] + [0.0] * 383
    far_vec = [0.0, 1.0] + [0.0] * 382
    add_resume_embedding(company.id, junior.id, "skills", close_vec)
    add_resume_embedding(company.id, senior.id, "skills", far_vec)

    unfiltered = search_by_vector(company.id, close_vec, "skills", k=1)
    assert unfiltered[0][0].resume_id == junior.id

    filtered = search_by_vector(company.id, close_vec, "skills", k=1, min_years=3.0)
    assert [row[0].resume_id for row in filtered] == [senior.id]


def test_search_by_vector_prefilters_grad_year_and_keeps_null_years(make_company):
    company = make_company("SQL Filter Grad Co")
    cand = add_candidate(company.id, "Cand", "grad@example.com")
    keep = add_resume(company.id, cand.id, {"source": "upload", "years_experience": None, "graduation_year": 2026})
    wrong_grad = add_resume(company.id, cand.id, {"source": "upload", "years_experience": 5.0, "graduation_year": 2023})
    no_grad = add_resume(company.id, cand.id, {"source": "upload", "years_experience": 5.0, "graduation_year": None})

    vec = [1.0] + [0.0] * 383
    for r in (keep, wrong_grad, no_grad):
        add_resume_embedding(company.id, r.id, "skills", vec)

    results = search_by_vector(company.id, vec, "skills", k=10, min_years=3.0, eligible_graduation_years=[2025, 2026])
    assert [row[0].resume_id for row in results] == [keep.id]


def test_search_by_vector_years_epsilon_and_zero_min(make_company):
    company = make_company("SQL Filter Eps Co")
    cand = add_candidate(company.id, "Cand", "eps@example.com")
    almost_one = add_resume(company.id, cand.id, {"source": "upload", "years_experience": 0.9999999})
    vec = [1.0] + [0.0] * 383
    add_resume_embedding(company.id, almost_one.id, "skills", vec)

    assert len(search_by_vector(company.id, vec, "skills", k=5, min_years=1.0)) == 1
    assert len(search_by_vector(company.id, vec, "skills", k=5, min_years=0.0, eligible_graduation_years=[])) == 1