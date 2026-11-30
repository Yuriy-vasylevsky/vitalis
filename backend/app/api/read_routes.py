"""Versioned read-only HTTP routes; each sync operation owns its connection."""
from datetime import date
from uuid import UUID
from fastapi import APIRouter,Query
from app.api.contracts import ProfilesDTO,DashboardDTO,ScoresDTO,DomainDTO,HistoryDTO,HealthDTO,ErrorDTO
from app.services.analytics_read import repository

router=APIRouter(prefix='/api/v1',tags=['Persisted synthetic analytics'],responses={code:{'model':ErrorDTO} for code in (404,409,422,500,503)})


@router.get('/health',response_model=HealthDTO)
def ready():
    with repository():return HealthDTO()


@router.get('/profiles',response_model=ProfilesDTO)
def profiles():
    with repository() as reader:return reader.profiles()


@router.get('/profiles/{profile_id}/dashboard',response_model=DashboardDTO)
def dashboard(profile_id:UUID,date:date|None=Query(None),algorithm_version:str|None=Query(None,max_length=100),
              recovery_id:str|None=Query(None,pattern='^[a-f0-9]{64}$'),vital_id:str|None=Query(None,pattern='^[a-f0-9]{64}$')):
    with repository() as reader:return reader.dashboard(str(profile_id),date,algorithm_version,recovery_id,vital_id)


@router.get('/profiles/{profile_id}/scores',response_model=ScoresDTO)
def scores(profile_id:UUID,start_date:date|None=None,end_date:date|None=None,limit:int=Query(31,ge=1,le=100),
           cursor:str|None=Query(None,max_length=1500),algorithm_version:str|None=Query(None,max_length=100)):
    with repository() as reader:return reader.scores(str(profile_id),start_date,end_date,limit,cursor,algorithm_version)


def domain_endpoint(domain):
    def endpoint(profile_id:UUID,start_date:date|None=None,end_date:date|None=None,limit:int=Query(31,ge=1,le=100),
                 cursor:str|None=Query(None,max_length=1500),algorithm_version:str|None=Query(None,max_length=100)):
        with repository() as reader:return reader.domains(str(profile_id),domain,start_date,end_date,limit,cursor,algorithm_version)
    return endpoint


for domain in ('sleep','activity','heart'):
    router.add_api_route('/profiles/{profile_id}/'+domain,domain_endpoint(domain),methods=['GET'],response_model=DomainDTO,name='read_'+domain)


@router.get('/profiles/{profile_id}/history',response_model=HistoryDTO)
def history(profile_id:UUID,start_date:date|None=None,end_date:date|None=None,limit:int=Query(30,ge=1,le=100),
            cursor:str|None=Query(None,max_length=1500),algorithm_version:str|None=Query(None,max_length=100)):
    with repository() as reader:return reader.history(str(profile_id),start_date,end_date,limit,cursor,algorithm_version)
