from django.test import SimpleTestCase, TestCase
from django.contrib.auth.models import User, Group
from django.core.exceptions import ValidationError
from auth.forms import UserRegistrationForm, FahrtStartenForm
from web.models import Zug, Fahrt
from django.utils import timezone


class UserRegistrationFormUnitTest(SimpleTestCase):

    def test_role_is_required(self):
        form = UserRegistrationForm()
        self.assertTrue(form.fields['role'].required)
        
    def test_form_fields(self):
        form = UserRegistrationForm()
        expected_fields = {
            'username', 'email',
            'password1', 'password2', 'role'
        }
        self.assertEqual(set(form.fields), expected_fields)    

    def test_missing_role(self):
        form = UserRegistrationForm()

        with self.assertRaises(ValidationError):
            form.fields['role'].clean(None)

    def test_widget_css_classes(self):
        form = UserRegistrationForm()

        for field in form.fields.values():
            self.assertIn('rounded-lg', field.widget.attrs['class'])

    def test_password_mismatch(self):
        form = UserRegistrationForm(data={
            'password1': 'SecurePassword123!',
            'password2': 'DifferentPassword123!'
        })
        form.full_clean()

        self.assertIn('password2', form.errors)
        self.assertEqual(
        form.errors.as_data()['password2'][0].code,
            'password_mismatch'
        )

    def test_password_match(self):
        form = UserRegistrationForm(data={
            'password1': 'SecurePassword123!',
            'password2': 'SecurePassword123!'
        })

        form.cleaned_data = form.data.copy()
        form.validate_passwords()

        self.assertNotIn('password2', form.errors) 



class UserRegistrationFormDatabaseTest(TestCase):
    def test_user_group_assignment(self):
        group = Group.objects.create(name='Fahrdienstleiter')

        form = UserRegistrationForm(data={
            'username': 'testuser',
            'email': 'test@example.com',
            'password1': 'SecurePassword123!',
            'password2': 'SecurePassword123!',
            'role': group.id
        })
        self.assertTrue(form.is_valid(), form.errors)

        user = form.save()

        self.assertTrue(
        user.groups.filter(id=group.id).exists()
        )


class FahrtStartenFormTest(TestCase):
    def test_available_trains(self):
        train = Zug.objects.create(zug_nummer='ICE 721')

        form = FahrtStartenForm()

        self.assertIn(train, form.fields['zug'].queryset)

    def test_active_trains_excluded(self):
        train = Zug.objects.create(zug_nummer='ICE 722')
        driver = User.objects.create_user(username='driver1')

        Fahrt.objects.create(
            zug=train,
            lokfuehrer=driver,
            fahrt_ende=None
        )

        form = FahrtStartenForm()

        self.assertNotIn(train, form.fields['zug'].queryset)

    def test_completed_trains_available(self):
        train = Zug.objects.create(zug_nummer='ICE 723')
        driver = User.objects.create_user(username='driver2')

        Fahrt.objects.create(
            zug=train,
            lokfuehrer=driver,
            fahrt_ende=timezone.now()
        )

        form = FahrtStartenForm()

        self.assertIn(train, form.fields['zug'].queryset)
