"""Read-only private evaluation reports. No client-supplied scoring."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from app.db.models import User, InterviewSession, Evaluation, AdaptiveInterview, AIEvaluationJob
from app.modules.auth.authorization import current_user
from app.modules.auth.router import db_session
from app.modules.evaluation.service import EvaluationReport
from app.modules.evaluation.recommendations import suggest_guides

router=APIRouter(prefix="/interviews")

@router.get("/{session_id}/evaluation")
def evaluation(session_id: int, request: Request, user: User=Depends(current_user), db=Depends(db_session)):
    session=db.scalar(select(InterviewSession).where(
        InterviewSession.id==session_id,InterviewSession.user_id==user.id))
    if session is None:
        raise HTTPException(404,"Interview not found")
    config=db.get(AdaptiveInterview,session_id)
    metadata={}
    if config is not None:
        if not getattr(request.app.state,"adaptive_fixture_enabled",False) or (config.provider,config.model)!=("fixture","offline"):
            raise HTTPException(503,"Adaptive evaluation not enabled")
        job=db.get(AIEvaluationJob,session_id)
        if job is not None and (job.provider,job.model)!=(config.provider,config.model):
            raise HTTPException(503,"Evaluation unavailable")
        metadata={"source":"offline_fixture","evaluation_state":job.status if job else "not_reserved"}
        if session.status=="completed" and (job is None or job.status!="completed"):
            raise HTTPException(503,"Evaluation unavailable")
    if config is None and session.practice_plan and session.status in ("submitted","completed"):
        from app.modules.evaluation.reference import load_report
        reference = load_report(db,session)
        if reference is not None:
            return {"status":session.status,"source":"server_reference_coverage","report":reference}
    if session.status!="completed":
        return {"status":session.status,"report":None,**metadata}
    result=db.scalar(select(Evaluation).where(Evaluation.session_id==session_id,Evaluation.version==1))
    if result is None:
        raise HTTPException(503,"Evaluation unavailable")
    try:
        report=EvaluationReport.model_validate_json(result.feedback)
        if report.overall != result.score:
            raise ValueError("Score mismatch")
    except ValueError:
        raise HTTPException(503,"Evaluation unavailable") from None
    return {"status":"completed","report":report.model_dump(),"recommended_guides":suggest_guides(report,session.level),**metadata}
