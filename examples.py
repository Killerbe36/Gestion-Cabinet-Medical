ch=3
print(ch)
classe="3A9"
print(f"classe : {classe}")

if ch== 3 :
    print("the value is 3")
else:
    print("the value is not 3")
print ("test")

if classe.startswith("3"):
    print("the class starts with 3")

class Person:
    #constructeur
    def __init__(self,name,age):
        self.name=name
        self.age=age

    def greet(self):
        print(f"hello, my name is {self.name} and i am {self.age} years old .")


p1=Person("alice",30)
p1.greet()

class Student(Person): #heritage
    def __init__(self,name,age):
        super().__init__(name,age)
        self.student_id=student_id 

    def greet(self):
        print(f"hello,my name is {self.name},i am {self.age} years old, and my student id is {self.student_id} .")

