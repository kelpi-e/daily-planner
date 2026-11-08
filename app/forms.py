from django import forms as f
from django.contrib.auth.password_validation import validate_password
from .models import Task,Event,Note,User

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

def clock():
    return f.DateTimeInput(format='%Y-%m-%dT%H:%M:%S',attrs={'type':'datetime-local','step':1})

class TaskForm(f.ModelForm):
    class Meta:
        model=Task
        fields=['title','description','due_date','status']
        widgets={'due_date':day()}

class NoteForm(f.ModelForm):
    class Meta:
        model=Note
        fields=['title','body','note_date']
        labels={'title':'Заголовок'}
        widgets={'note_date':day()}

class EventForm(f.ModelForm):
    class Meta:
        model=Event
        fields=['title','starts_at','ends_at','location']
        widgets={'starts_at':clock(),'ends_at':clock(),'location':f.TextInput()}
    def clean(self):
        data=super().clean()
        for k in ('starts_at','ends_at'):
            t=data.get(k)
            if t and (t.tzinfo or t.microsecond):
                self.add_error(k,'Укажите время UTC с точностью до секунды.')
        if data.get('ends_at') and data.get('starts_at') and data['ends_at']<=data['starts_at']:
            self.add_error('ends_at','Окончание должно быть позже начала.')
        return data

FORMS={'task':TaskForm,'event':EventForm,'note':NoteForm}
