from django.db import models

# Create your models here.

class Student(models.Model):
    cin =models.CharField(max_length=8,unique=True)
    firstName=models.CharField(max_length=30)
    lastName=models.CharField(max_length=30)
    date_of_birth=models.DateField(blank=True,null=True)
    level=models.IntegerField(choices=[(1,'1A'),(2,'2A'),(3,'3A')],default=1)
    email=models.EmailField(unique=True)
    adress=models.CharField(max_length=8,blank=True)


    def __str__(self):
        return f"{self.firdtName} - {self.lastName}"
