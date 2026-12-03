"""
Python will interact with postgresql directly without any fastapi routes or endpoints
"""

# STEP - 1 Get the url from .env 

import os
from dotenv import load_dotenv
load_dotenv()
from sqlalchemy import create_engine,text,Column,String,Integer
from sqlalchemy.orm import sessionmaker,declarative_base
DATABASE_URL=os.getenv("DATABASE_URL")

print(DATABASE_URL)

# STEP - 2 Engine = the road to the DATABASE
engine= create_engine(DATABASE_URL)
with engine.connect() as conn:
    version=conn.execute(text("SELECT version()")).scalar()
    print(version.split(",")[0])
# STEP - 3 Define Base and Model


""""
DeclarativeBase -> SQLAlchemy's parent class that gives "tables powers" we make OUR OWN Base once, and every table inherits from it.

Like Pydantic : BaseModel gives validations
Base: Gives table creation powers

"""
class Base(declarative_base):
    pass

class StudentDB(Base):
    __tablename__="student_records"
    id = Column(String,primary_key =True)
    name= Column(String(50),nullable=False)
    age= Column(Integer,nullable=False)
    course=Column(String(50),nullable=False)
    marks=Column(Integer,nullable=False)
    email=Column(String,unique=True,nullable=False)

#bind=engine -> Attach to: Create the table inside This database
Base.metadata.create_all(bind=engine)
print("Table ready...")
    

# Step 4 : Session = One Visit , Open , Do Work, Commit , close (from client to database and databse to clint roution is called an a session)
SessionLocal=sessionmaker(bind=engine)


with SessionLocal() as db:
   if db.get(StudentDB,"S002") is None:
     db.add(StudentDB(
        id="S002",
        name="Rohit Prjapat",
        age=21,
        course="SSC",
        marks=99,
        email="rohit@gmail.com"
     ))
    
     db.commit()
     print("Record inserted successfuly.")    
   else:
       print("Record already exits!") 
       
       
# Read it Back

# for i in db.query(StudentDB).all():
#     print(i.id, i.name, i.age, i.marks, i.course, i.email)       
    
#Update
rohit=db.get(StudentDB,"S002")
rohit.age=27
db.commit()

    