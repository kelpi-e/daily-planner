from django import forms as f
from django.contrib.auth.password_validation import validate_password
from .models import Task,User

class Login(f.Form):
    email=f.EmailField(label='Электронная почта',max_length=254)
    password=f.CharField(label='Пароль',strip=False,widget=f.PasswordInput)
    def clean_email(self):
        return self.cleaned_data['email'].lower()

class Registration(Login):
    password=f.CharField(label='Пароль',min_length=8,strip=False,widget=f.PasswordInput,
                         validators=[validate_password],help_text='Не менее 8 символов')
    def clean_email(self):
        email=super().clean_email()
        if User.objects.filter(email=email).exists():
            raise f.ValidationError('Этот адрес уже зарегистрирован.')
        return email

def day():
    return f.DateInput(format='%Y-%m-%d',attrs={'type':'date'})

class TaskForm(f.ModelForm):
    class Meta:
        model=Task
        fields=['title','description','due_date','status']
        widgets={'due_date':day()}
