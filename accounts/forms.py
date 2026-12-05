from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from .models import UserProfile, Location, Product, CommunityPost, Message




class KaLocalRegistrationForm(UserCreationForm):
    full_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'class': 'kl-input', 'placeholder': 'e.g., Juan Dela Cruz'})
    )
    email = forms.EmailField(
        max_length=150,
        required=True,
        widget=forms.EmailInput(attrs={'class': 'kl-input', 'placeholder': 'name@example.com'})
    )
    role = forms.ChoiceField(
        choices=UserProfile.ROLE_CHOICES,
        required=True,
        initial=UserProfile.ROLE_CONSUMER,
        widget=forms.RadioSelect()
    )
    location = forms.ModelChoiceField(
        queryset=Location.objects.all(),
        required=True,
        empty_label="Select your Barangay in Cebu City",
        widget=forms.Select(attrs={'class': 'kl-input'})
    )
    contact_number = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'class': 'kl-input', 'placeholder': 'e.g., 09171234567 (Optional)'})
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'kl-input',
            'rows': 3,
            'placeholder': 'Tell your barangay about yourself or your store... (Optional)'
        })
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'full_name', 'email', 'role', 'location', 'contact_number', 'bio')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'kl-input',
            'placeholder': 'Choose a unique username'
        })
        self.fields['password1'].widget.attrs.update({
            'class': 'kl-input',
            'placeholder': 'Enter a strong password'
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'kl-input',
            'placeholder': 'Confirm your password'
        })

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if User.objects.filter(email__iexact=email).exists() or UserProfile.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            UserProfile.objects.create(
                user=user,
                full_name=self.cleaned_data['full_name'],
                email=self.cleaned_data['email'],
                role=self.cleaned_data['role'],
                location=self.cleaned_data['location'],
                contact_number=self.cleaned_data.get('contact_number', ''),
                bio=self.cleaned_data.get('bio', ''),
            )
        return user


class UserProfileUpdateForm(forms.ModelForm):
    username = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'class': 'kl-input'})
    )

    class Meta:
        model = UserProfile
        fields = ['full_name', 'email', 'location', 'contact_number', 'bio', 'is_active_member']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'kl-input'}),
            'email': forms.EmailInput(attrs={'class': 'kl-input'}),
            'location': forms.Select(attrs={'class': 'kl-input'}),
            'contact_number': forms.TextInput(attrs={'class': 'kl-input', 'placeholder': 'e.g., 09171234567'}),
            'bio': forms.Textarea(attrs={'class': 'kl-input', 'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        self.user_instance = kwargs.pop('user_instance', None)
        super().__init__(*args, **kwargs)
        if self.user_instance:
            self.fields['username'].initial = self.user_instance.username

    def clean_username(self):
        username = self.cleaned_data.get('username', '').strip()
        if User.objects.filter(username__iexact=username).exclude(pk=self.user_instance.pk).exists():
            raise forms.ValidationError("This username is already taken by another user.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        if UserProfile.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This email address is already registered to another user.")
        return email

    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.user_instance:
            self.user_instance.username = self.cleaned_data['username']
            self.user_instance.email = self.cleaned_data['email']
            if commit:
                self.user_instance.save()
        if commit:
            profile.save()
        return profile

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'description', 'price', 'category', 'image', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'kl-input', 'placeholder': 'e.g., Fresh Ripe Mangoes (1kg)'}),
            'description': forms.Textarea(attrs={'class': 'kl-input', 'rows': 3, 'placeholder': 'Describe your product...'}),
            'price': forms.NumberInput(attrs={'class': 'kl-input', 'step': '0.01', 'placeholder': '0.00'}),
            'category': forms.Select(attrs={'class': 'kl-input'}),
            'image': forms.ClearableFileInput(attrs={'class': 'kl-input'}),
            'is_active': forms.CheckboxInput(attrs={}),
        }

    def clean_name(self):
        name = self.cleaned_data.get('name', '').strip()
        if not name:
            raise forms.ValidationError("Product name cannot be blank.")
        return name

    def clean_price(self):
        price = self.cleaned_data.get('price')
        if price is None or price <= 0:
            raise forms.ValidationError("Price must be greater than ₱0.00 (BR-04).")
        return price

class CommunityPostForm(forms.ModelForm):
    class Meta:
        model = CommunityPost
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={
                'class': 'kl-input',
                'rows': 3,
                'placeholder': 'Share a request, thought, or market update with your barangay...',
            })
        }
        error_messages = {
            'content': {
                'required': 'Post content cannot be empty.',
            }
        }

    def clean_content(self):
        content = self.cleaned_data.get('content', '').strip()
        if not content:
            raise forms.ValidationError("Post content cannot be empty.")
        if len(content) > 1000:
            raise forms.ValidationError("Post content cannot exceed 1,000 characters.")
        return content

class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ['body']
        widgets = {
            'body': forms.TextInput(attrs={
                'id': 'chat-msg',
                'class': 'kl-input',
                'placeholder': 'Type a message...',
                'autocomplete': 'off',
            })
        }
        error_messages = {
            'body': {
                'required': 'Message cannot be empty.',
            }
        }

    def clean_body(self):
        body = self.cleaned_data.get('body', '').strip()
        if not body:
            raise forms.ValidationError("Message cannot be empty.")
        if len(body) > 1000:
            raise forms.ValidationError("Message cannot exceed 1,000 characters.")
        return body