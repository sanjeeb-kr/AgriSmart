# ==============================================================================
# MODULE: GOVERNMENT WELFARE SCHEMES ROUTER
# ==============================================================================
# Provides scheme browsing, personalized land eligibility matching, and TF-IDF search.
# ==============================================================================

from typing import List
from fastapi import APIRouter, Request, Depends, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.database import get_db
from app.models import Scheme, Land
from app.auth import get_current_user_optional

router = APIRouter(prefix="/schemes", tags=["schemes"])


# ------------------------------------------------------------------------------
# Task 1: TF-IDF Semantic Scheme Search Helper
# ------------------------------------------------------------------------------
def rank_schemes_by_similarity(query_text: str, schemes: List[Scheme]) -> List[Scheme]:
    """Ranks agricultural schemes using TF-IDF term vectors and cosine similarity."""
    if not query_text or not schemes:
        return schemes
        
    corpus = [f"{s.name} {s.category} {s.description} {s.benefits} {s.eligibility}" for s in schemes]
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        tfidf_matrix = vectorizer.fit_transform(corpus)
        query_vec = vectorizer.transform([query_text])
        similarities = cosine_similarity(query_vec, tfidf_matrix).flatten()
        
        scored = list(zip(schemes, similarities))
        scored.sort(key=lambda x: x[1], reverse=True)
        return [s for s, sim in scored if sim > 0.0] or schemes
    except Exception:
        return schemes


# ------------------------------------------------------------------------------
# Task 2: Government Schemes Directory View
# ------------------------------------------------------------------------------
@router.get("", response_class=HTMLResponse)
def schemes_page(
    request: Request,
    query: str = Query(""),
    category: str = Query("All"),
    state: str = Query("All"),
    db: Session = Depends(get_db)
):
    """Renders welfare schemes with personalized recommendations based on land size."""
    user = get_current_user_optional(request, db)
    if not user:
        return RedirectResponse(url="/login")
        
    all_schemes = db.query(Scheme).filter(Scheme.is_active == True).all()
    
    # Identify recommended schemes matching user state and total farm acreage
    user_lands = db.query(Land).filter(Land.user_id == user.id).all()
    total_area = sum(l.area_acres for l in user_lands)
    user_state = user.state or (user_lands[0].state if user_lands else "All")
    
    recommended_schemes = []
    for s in all_schemes:
        state_match = (s.applicable_states == "All" or user_state.lower() in s.applicable_states.lower())
        land_match = (s.min_land_acres <= total_area <= s.max_land_acres)
        if state_match and land_match:
            recommended_schemes.append(s)
            
    # Apply category and state filters
    filtered = all_schemes
    if category and category != "All":
        filtered = [s for s in filtered if s.category.lower() == category.lower()]
    if state and state != "All":
        filtered = [s for s in filtered if s.applicable_states == "All" or state.lower() in s.applicable_states.lower()]
        
    # Apply semantic search if query is provided
    if query.strip():
        filtered = rank_schemes_by_similarity(query.strip(), filtered)
        
    categories = sorted(list(set(s.category for s in all_schemes)))
    
    return request.app.state.templates.TemplateResponse(
        "schemes/index.html",
        {
            "request": request,
            "user": user,
            "schemes": filtered,
            "recommended_schemes": recommended_schemes[:3],
            "categories": categories,
            "selected_category": category,
            "selected_state": state,
            "search_query": query,
            "total_schemes": len(filtered)
        }
    )
