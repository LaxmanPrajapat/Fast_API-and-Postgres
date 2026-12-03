from dotenv import load_dotenv
import os
from sqlalchemy import create_engine,text,Column,String,Integer,func
from sqlalchemy.orm import sessionmaker,DeclarativeBase
from pydantic import Field,BaseModel,EmailStr,field_validator,computed_field,ConfigDict
from fastapi import HTTPException,Query
from fastapi.middleware.cors import CORSMiddleware
# Part 1: Load DATABASE_URL from the .env file
load_dotenv()
DATABASE_URL=os.getenv("DATABASE_URL")

print(DATABASE_URL)

# Part 2: Create the engine (Connection to postgreSQL)

engine=create_engine(DATABASE_URL)
with engine.connect() as conn:
    version=conn.execute(text("SELECT Version()")).scalar()
    print("Connection version",version.split(",")[0])


# Part 3: create SessionLocal and Base

sessionLocal=sessionmaker(bind=engine)
db=sessionLocal()

class Base(DeclarativeBase):
    pass

# Part 4: Create the StudentDB table

class StudentDB(Base):
    __tablename__= "student_records"
    id=Column(String,primary_key=True)
    name=Column(String(50),nullable=False)
    age=Column(Integer,nullable=False)
    course=Column(String(50),nullable=False)
    marks=Column(Integer,nullable=False)
    email=Column(String,nullable=False,unique=True)


#bind=engin --> every session travels to this road
Base.metadata.create_all(bind=engine)
print("Table ready...")    

# Part 5: Pydantic schemas for input (StudentCreate,StudentUpdate)

class StudentCreate(BaseModel):
    id:str=Field(...,examples=["S001,S002,S003,.."])
    name:str=Field(...,min_length=2,max_length=50)
    age:int=Field(...,ge=1,le=120)
    email:EmailStr=Field(...)
    course:str=Field(...)
    marks:int=Field(...,ge=0,le=100)
    
@field_validator("name")
@classmethod
def check_name(cls,value):
    if not value.replace(" ","").isalpha():
        raise ValueError("Name must conatin only latters and spaces") 
    return value.title()
 
class StudentUpdate(BaseModel):
    name:str|None=Field(None,min_length=2,max_length=50)
    age:int|None=Field(None,ge=1,le=120)
    email:EmailStr|None=Field(None)
    course:str|None=Field(None)
    marks:int|None=Field(None,ge=0,le=100)

@field_validator("name")
@classmethod
def check_name(cls,value):
    if not value.replace(" ","").isalpha():
        raise ValueError("Name must contain letters and spaces")    
    return value.title()
# Part 6: Pydantic schemas for output (StudentResponse, StudentPage, Message)  

class StudentResponse(StudentCreate):
    # ConfigDict method is used for convert dicasnary to object
    model_config=ConfigDict(from_attributes=True) 
    
    @computed_field
    @property
    def grad(self)->str:
        if self.marks>=90:
            return "A+"
        elif self.marks>=80:
            return "A"
        elif self.marks>=70:
            return "B"
        elif self.marks>=50:
            return "C"    
        elif self.marks>=40:
            return "D"
        else:
            return "F"
        
    
 
# Part 7: get_db() - one session per request
# Opens a session, gives it to the endpoint, always closes it, replaces load_data/


#Opens a session, pauses at yield while the endpoint doest its work and once the endpoint completed it's work the session will be closed.
def get_db():
    db=sessionLocal()
    try:
        # given an puse to the database session in opne state
        yield db
    finally:
        db.close()
            
# Part 8: Create the FastAPI app
from fastapi import FastAPI,Path,Depends
from sqlalchemy.orm import Session

app=FastAPI()
@app.get("/",tags=["GET ROUTES"])
def home():
    return ("This is home page")

origins = [
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "https://fast-api-and-postgres-1-hwqa.onrender.com/"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)  
# Part 9: GET one student

@app.get("/student/{student_id}",response_model=StudentResponse ,tags=["GET ROUTES"])
def get_student(
    student_id:str = Path(...,description="The Id of the student"),
    # Depends funcation use used for give proprity to get_db method . Before running the endpoint, run the get_db() funcation and give me what it returns
     db: Session=Depends(get_db)
               ):
    student=db.get(StudentDB,student_id)
    if student is None:
        raise HTTPException(status_code=404,detail=f"Student with  the Id {student_id} not found")  

    return student 
# Part 10: Post- Create a studentf
from sqlalchemy.exc import IntegrityError
@app.post("/CreateStudent",response_model=StudentResponse,status_code=201,tags=["POST ROUTES"])
def CreateStudent(student:StudentCreate,db:Session=Depends(get_db)):
    # Check is some id is exists or not
    if db.get(StudentDB,student.id):
        raise HTTPException(status_code=400,detail=f"Student with the Id {student.id} already exists")
    
    newStudent=StudentDB(**student.model_dump())
    db.add(newStudent)
    
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400,detail=f"Email {student.email} is already used by another student")
        
    db.refresh(newStudent)
    return newStudent


# Part 11: PUT- update a student
@app.put('/UpdateStudent/{student_id}',tags=["PUT ROUTES"])
def update_student(student_update:StudentUpdate,
                   student_id:str=Path(...,description="The Id of Student S001, S002, S003"),
                   db:Session=Depends(get_db)):    
    student=db.get(StudentDB,student_id)
    if student is None:
        raise HTTPException(status_code=404,detail=f"Student with this student_id: {student_id} Not Found!")
    
    changes= student_update.model_dump(exclude_unset=True) #only fields sent
    
    for key, value in changes.items():
        setattr(student,key,value)
    
    try:    
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400,detail=f"Email {student.email}is already used by another student")
    
    db.refresh(student)
    return student    

# Part 12: DELETE - remove a student
@app.delete('/DeleteStudent/{student_id}',tags=["DELETE ROUTES"])
def delete_student(student_id:str=Path(...,description="The ID of Student you want to delete"),
                   db:Session=Depends(get_db)):
     student=db.get(StudentDB,student_id)
     if student is None:
         raise HTTPException(status_code=404,detail=f"Student with this id: {student_id} Not Found")
     
     db.delete(student)
     db.commit()
     return {"message":f"Student: {student_id} deleted successfully","student":student}

# Part 13: GET all students (filter + sort + paginate)
SORT_FIELDS=["marks","age","name"]
SORT_ORDER=["asc","desc"]
@app.get('/students',tags=["GET ROUTES"])
def get_all(
            course:str| None=Query(None,description="show only students in this course", examples=["Python"]),
            db:Session=Depends(get_db),
            sort_by:str|None=Query(None, description="Sort by marks, name, age",examples=["name","marks","age"]),
            order: str=Query("asc",description="asc or desc",examples=["asc","desc"]),
          
            page:int=Query(1,ge=1,description="Which page you want (start from 1)"),
            limit:int=Query(2,ge=1,le=100,description="How many students on one page (1 to 100)")
            
            ):
    if sort_by is not None and sort_by not in SORT_FIELDS:
        raise HTTPException(status_code=400,detail=f"Invalid sort by {sort_by} , Choose from {SORT_FIELDS}")
    
    if order is not None and order not in SORT_ORDER:
        raise HTTPException(status_code=400,detail=f"Invalid Sort_order by {order}, Choose from {order}")    
    query=db.query(StudentDB) #SELECT * FROM student_records    
    if course:
        query=query.filter(func.lower(StudentDB.course)== course.lower())
    total_students=query.count()
    
    if sort_by:
        column=getattr(StudentDB,sort_by) #"marks" -> studentDB.marks
        if order=="desc":
            query=query.order_by(column.desc())
        else:
            query=query.order_by(column.asc())    
    else:
        query=query.order_by(StudentDB.id) #Fixed Order, so pages never repeat a student
            
    start =(page-1)*limit
    students=query.offset(start).limit(limit).all()
    
    return{
       "page":page,
       "limit":limit,
       "total_student":total_students,
       "students":students
   }
    
    

