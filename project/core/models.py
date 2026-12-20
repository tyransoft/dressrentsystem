from datetime import date
from decimal import Decimal
import random
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.db.models import Sum
from django.core.validators import MinValueValidator
import random
import json
from django.db import transaction
import qrcode
from io import BytesIO
from django.conf import settings
from django.core.files import File
from django.db import models
from .models import *
from django.utils import timezone
from datetime import date, datetime
from django.core.cache import cache


def default_date():
    return timezone.now().date()

class Role(models.TextChoices):
    SUPER_ADMIN = 'super_admin', 'مدير النظام'
    EMPLOYEE = 'employee', 'موظف'
    ACCOUNTANT = 'accountant', 'محاسب'
    PRODUCT_MANAGER = 'product_manager', 'مسؤول منتجات'


class CustomUser(AbstractUser):
    role = models.CharField(max_length=15, choices=Role.choices, default=Role.EMPLOYEE, verbose_name='الدور')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'مستخدم'
        verbose_name_plural = 'المستخدمون'

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    def is_main_admin(self):
        return self.role == Role.SUPER_ADMIN

    def is_accountant(self):
        return self.role == Role.ACCOUNTANT

    def is_product_manager(self):
        return self.role == Role.PRODUCT_MANAGER

    def can_see_all_data(self):
        return self.role in [Role.SUPER_ADMIN,  Role.ACCOUNTANT]


    def is_employee(self):
        return self.role == Role.EMPLOYEE
    
    def get_invoices_total(self, start_date=None, end_date=None):
        qs = Invoice.objects.filter(created_by=self).exclude(status=InvoiceStatus.CANCELLED)
        if start_date:
            qs = qs.filter(created_at__date__gte=start_date)
        if end_date:
            qs = qs.filter(created_at__date__lte=end_date)
        result = qs.aggregate(total=Sum('total_amount'))['total']
        return result or 0

    def get_invoices_count(self, start_date=None, end_date=None):
        qs = Invoice.objects.filter(created_by=self).exclude(status=InvoiceStatus.CANCELLED)
        if start_date:
            qs = qs.filter(created_at__date__gte=start_date)
        if end_date:
            qs = qs.filter(created_at__date__lte=end_date)
        return qs.count()

    def get_today_income(self):
        today = timezone.now().date()
        return self.get_invoices_total(today, today)

    def get_month_income(self):
        today = timezone.now()
        start = today.replace(day=1).date()
        end = today.date()
        return self.get_invoices_total(start, end)

    def get_year_income(self):
        today = timezone.now()
        start = today.replace(month=1, day=1).date()
        end = today.date()
        return self.get_invoices_total(start, end)
class Category(models.Model):
    name = models.CharField(max_length=200, verbose_name='اسم الفئة')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'فئة'
        verbose_name_plural = 'الفئات'
        ordering = ['name']

    def __str__(self):
        return self.name


class Dstatus(models.TextChoices):
    RENTED = 'rented' ,'مستأجر'
    AVAILABLE ='available' ,'متاح'
    INCLEAN = 'inclean','قيد التنظيف'
    INREPAIR ='inrepair','قيد الصيانة'
    SOLD='sold','تم بيعه'



class Product(models.Model):
    name = models.CharField(max_length=200, verbose_name='اسم الفستان')

    barcode = models.CharField(max_length=100, blank=True, verbose_name='الباركود')
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='الفئة', related_name='products'
    )
    
    cost_price = models.DecimalField(max_digits=12, decimal_places=2,default=0.0, verbose_name='سعر التكلفة')
    selling_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='سعر الايجار')
    status = models.CharField(max_length=20,choices=Dstatus.choices, default=Dstatus.AVAILABLE, verbose_name='حالة الفستان')
    size= models.CharField(max_length=20,blank=True,null=True, verbose_name='مقاس الفستان')
    color = models.CharField(max_length=20,blank=True,null=True , verbose_name='لون  الفستان')
    image = models.ImageField(upload_to='products/',blank=True,null=True,verbose_name='الصورة الرئيسية',)
    image_2 = models.ImageField(upload_to='products/',blank=True,null=True,verbose_name='الصورة الثانية',)
    image_3 = models.ImageField(upload_to='products/',blank=True,null=True,verbose_name='الصورة الثالثة',)
    qr = models.ImageField(upload_to='qr/',blank=True,null=True)

    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'فستان'
        verbose_name_plural = 'الفساتين'
        ordering = ['name']
    def generate_qr(self):
      base_url = getattr(settings, "SITE_URL", "https://dressrent.tip2.libyanspider.cloud/")
    
      product_url = f"{base_url}/products/qr/{self.barcode}/"

    
      qr = qrcode.QRCode(
        version=1,
        box_size=10,
        border=4
      )
    
      qr.add_data(product_url)  
      qr.make(fit=True)
    
      img = qr.make_image(fill_color="black", back_color="white")
    
      buffer = BytesIO()
      img.save(buffer, format="PNG")
      buffer.seek(0)
    
      filename = f"product_qr_{self.id}.png"
    
      self.qr.save(filename, File(buffer), save=False)
    @staticmethod
    def generate_barcode():
        while True:
            barcode = ''.join(str(random.randint(0, 9)) for _ in range(5))
            if not Product.objects.filter(barcode=barcode).exists():
                return barcode

    def save(self, *args, **kwargs):
        if not self.barcode:
            self.barcode = self.generate_barcode()
        super().save(*args, **kwargs)
        if not self.qr:
         self.generate_qr()
         super().save(update_fields=['qr'])
    def __str__(self):
        return f"{self.name} ({self.barcode})"

    def is_available(self):
        return self.status == Dstatus.AVAILABLE

    def is_rented(self):
        return self.status == Dstatus.RENTED

    def is_inclean(self):
        return self.status == Dstatus.INCLEAN

    def is_inrepair(self):
        return self.status == Dstatus.INREPAIR

    def is_sold(self):
        return self.status == Dstatus.SOLD 
    

    @property
    def is_cost_covered(self):
       from django.db.models import Sum
       from decimal import Decimal

       rental_revenue = self.invoiceitem_set.filter(
              invoice__invoice_type=InvoiceType.RENT,
       ).exclude(
              invoice__status=InvoiceStatus.CANCELLED,
       ).aggregate(
              total=Sum('total_price')
       )['total'] or Decimal('0.00')

       old_revenue = self.old_revenues.aggregate(
              total=Sum('amount')
       )['total'] or Decimal('0.00')
 
       total_revenue = rental_revenue + old_revenue
       return total_revenue >= (self.cost_price or Decimal('0.00'))



class PaymentMethod(models.Model):
  
    name = models.CharField(max_length=100, verbose_name='اسم طريقة الدفع')
    increase_percentage = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=0,
        verbose_name='نسبة الزيادة %',
        help_text='النسبة المئوية التي تضاف على إجمالي الفاتورة'
    )

    is_active = models.BooleanField(default=True, verbose_name='نشط')
    is_default = models.BooleanField(default=False, verbose_name='الطريقة الافتراضية')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'طريقة دفع'
        verbose_name_plural = 'طرق الدفع'
        ordering = ['-is_default', 'name']

    def __str__(self):
        increase_text = f" (+{self.increase_percentage}%)" if self.increase_percentage > 0 else ""
        return f"{self.name}{increase_text}"

    def save(self, *args, **kwargs):
        if self.is_default:
            PaymentMethod.objects.exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)

    @classmethod
    def get_default_method(cls):
        default = cls.objects.filter(is_default=True, is_active=True).first()
        if not default:
            default = cls.objects.filter(is_active=True).first()
        return default        

class repairandcleanprovider(models.Model):
    name = models.CharField(max_length=200, verbose_name='اسم مزود الخدمة')
    phone = models.CharField(max_length=20, blank=True, null=True, verbose_name='رقم الهاتف')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مزود خدمة الصيانة والتنظيف'
        verbose_name_plural = 'مزودي خدمات الصيانة والتنظيف'
        ordering = ['name']

    def __str__(self):
        return self.name
    
    
    def get_total_services(self):
        return self.services.count()
    
    def get_total_services_cost(self):
        return sum(service.total_cost for service in self.services.all())
    
    def get_total_paid(self):
        return sum(payment.amount for payment in self.payments.filter(status='paid'))
    
    def get_total_pending(self):
        return sum(payment.amount for payment in self.payments.filter(status='pending'))
    
    def get_total_remaining(self):
        total_services = self.get_total_services_cost()
        total_paid = self.get_total_paid()
        return total_services - total_paid
    
    def get_unpaid_services(self):
        return self.services.filter(payment_status__in=['unpaid', 'partial'])
    
    def get_paid_services(self):
        return self.services.filter(payment_status='paid')
    
    def get_total_unpaid_amount(self):
        unpaid_services = self.get_unpaid_services()
        return sum(service.get_remaining_amount() for service in unpaid_services)

    
class ProviderPayment(models.Model):
    PAYMENT_STATUS = {
        ('pending', 'معلق'),
        ('paid', 'مدفوع'),
        ('cancelled', 'ملغي'),
    }
    
    provider = models.ForeignKey(
        repairandcleanprovider,
        on_delete=models.CASCADE,
        verbose_name='مزود الخدمة',
        related_name='payments'
    )
    service = models.ForeignKey(
        'RepairAndClean',
        on_delete=models.CASCADE,
        verbose_name='خدمة الصيانة',
        related_name='payments',
        null=True,
        blank=True
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='المبلغ')
    payment_date = models.DateField(verbose_name='تاريخ الدفع')
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='pending', verbose_name='الحالة')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'دفع لمزود الخدمة'
        verbose_name_plural = 'مدفوعات مزودي الخدمة'

        ordering = ['-payment_date']

    def __str__(self):
        return f"{self.provider.name} - {self.amount} - {self.payment_date}"
    
    def save(self, *args, **kwargs):
        if self.service and self.status == 'paid':
            self.service.paid_amount += self.amount
            self.service.update_payment_status()
        
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.service and self.status == 'paid':
            self.service.paid_amount -= self.amount
            self.service.update_payment_status()
        
        super().delete(*args, **kwargs)

class RepairAndClean(models.Model):
    KIND = {
        ('repair', 'تصليح'),
        ('clean', 'تنظيف')
    }
    STATUS = {
        ('inwork', 'قيد التنفيذ'),
        ('finished', 'تم الاستلام')
    }
    PAYMENT_STATUS = {
        ('unpaid', 'غير مدفوعة'),
        ('partial', 'مدفوعة جزئياً'),
        ('paid', 'مدفوعة بالكامل'),
    }

    product = models.ForeignKey(
        'Product', 
        on_delete=models.CASCADE,
        verbose_name='الفستان',
        related_name='repairs'
    )
    provider = models.ForeignKey(
        'repairandcleanprovider',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='مزود الخدمة',
        related_name='services'
    )
    status = models.CharField(max_length=20, choices=STATUS, verbose_name='حالة الصيانة', default='inwork')
    kind = models.CharField(max_length=20, choices=KIND, verbose_name='نوع الصيانة')
    start_date = models.DateField(verbose_name='تاريخ بداية الصيانة') 
    finish_at = models.DateField(verbose_name='تاريخ انتهاء الصيانة')
    total_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='تكلفة الصيانة')
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='المبلغ المدفوع')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='unpaid', verbose_name='حالة الدفع')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'التنظيف والصيانة'
        verbose_name_plural = 'التنظيف والصيانة'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.product.name} - {self.get_kind_display()} - {self.created_at.strftime('%Y-%m-%d')}"

    def get_remaining_amount(self):
        return self.total_cost - self.paid_amount

    def get_payment_percentage(self):
        if self.total_cost == 0:
            return 0
        return (self.paid_amount / self.total_cost) * 100

    def update_payment_status(self):
        if self.paid_amount >= self.total_cost:
            self.payment_status = 'paid'
        elif self.paid_amount > 0:
            self.payment_status = 'partial'
        else:
            self.payment_status = 'unpaid'
        self.save(update_fields=['payment_status'])

    def mark_as_finished(self):
        self.status = 'finished'
        self.save()

    def save(self, *args, **kwargs):
        if self.start_date and self.finish_at and self.start_date > self.finish_at:
            raise ValueError("تاريخ البداية يجب أن يكون قبل تاريخ النهاية")
        
        is_new = self.pk is None
        old_cost = 0
        old_paid = 0
        
        if not is_new:
            old_instance = RepairAndClean.objects.get(pk=self.pk)
            old_cost = old_instance.total_cost
            old_paid = old_instance.paid_amount
        
        if self.paid_amount >= self.total_cost:
            self.payment_status = 'paid'
        elif self.paid_amount > 0:
            self.payment_status = 'partial'
        else:
            self.payment_status = 'unpaid'
        
        super().save(*args, **kwargs)
        
        if self.product:
            if is_new:
                self.product.cost_price += self.total_cost
            else:
                self.product.cost_price -= old_cost
                self.product.cost_price += self.total_cost
            
            if self.kind == 'clean':
                self.product.status = Dstatus.INCLEAN 
            else:
                self.product.status = Dstatus.INREPAIR
            
            self.product.save()    

from django.db.models.functions import Coalesce

class Customer(models.Model):
    full_name = models.CharField(max_length=40, verbose_name='الاسم الكامل')
    phone = models.CharField(max_length=20, unique=True, verbose_name='رقم الهاتف')

    debt_balance = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        verbose_name='رصيد الدين'
    )

    is_active = models.BooleanField(default=True, verbose_name='نشط')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'عميل'
        verbose_name_plural = 'العملاء'
        ordering = ['full_name']

    def __str__(self):
        return f"{self.full_name} ({self.phone})"


    @property
    def total_debt(self):
        return self.debt_balance

    def calculate_debt(self):
        return Invoice.objects.filter(
            customer=self
        ).exclude(
            status=InvoiceStatus.CANCELLED
        ).aggregate(
            total=Coalesce(
                Sum('remaining_amount'),
                Decimal('0.00')
            )
        )['total'] or Decimal('0.00')


class CustomerPayment(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='payments',  null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='المبلغ المسدد')
    payment_date = models.DateField( verbose_name='تاريخ التسديد')
    payment_method = models.ForeignKey(
        'PaymentMethod',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='customer_payments',
        verbose_name='طريقة الدفع'
    )
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    receipt_number = models.CharField(max_length=50, unique=True, blank=True, verbose_name='رقم الإيصال')
    created_by = models.ForeignKey('core.CustomUser', on_delete=models.SET_NULL, null=True, verbose_name='تم بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)
    invoice = models.ForeignKey('Invoice',on_delete=models.SET_NULL,null=True,blank=True,related_name='customer_payments',verbose_name='الفاتورة المرتبطة')
    class Meta:
        verbose_name = 'تسديد دين عميل'
        verbose_name_plural = 'تسديدات ديون العملاء'
        ordering = ['-payment_date']
    
    def __str__(self):
        return f"{self.customer.full_name if self.customer else 'Unknown Customer'} - {self.amount} - {self.payment_date}"

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = self._generate_receipt_number()
        super().save(*args, **kwargs)
    

    def _generate_receipt_number(self):
       from django.utils import timezone
       from core.models import CustomerPayment

       date_str = timezone.now().strftime('%Y%m%d')
       prefix = date_str

       last_number = CustomerPayment.objects.filter(
              receipt_number__startswith=prefix
       ).order_by('-receipt_number').values_list(
              'receipt_number', flat=True
       ).first()

       if last_number:
              try:
                     next_number = int(last_number[len(prefix):]) + 1
              except ValueError:
                     next_number = 1
       else:
              next_number = 1

       while True:
              receipt_number = f"{prefix}{next_number:04d}"

              exists = CustomerPayment.objects.filter(
                     receipt_number=receipt_number
              ).exists()

              if not exists:
                     return receipt_number

              next_number += 1

 
class InvoiceType(models.TextChoices):
    RENT = 'rent', 'إيجار'
    SALE = 'sale', 'بيع'

class InvoiceStatus(models.TextChoices):
    DRAFT = 'draft', 'مسودة'
    PENDING = 'pending', 'قيد الانتظار'
    PAID = 'paid', 'مدفوعة غير مستلمة'
    PARTIAL = 'partial', 'مدفوعة جزئياً'
    CANCELLED = 'cancelled', 'ملغاة'
    DELIVERED = 'delivered', 'تم التسليم للعميل'
    RECIEVED='recieved','مستلمة و مدفوعة'
    OVERDUE = 'overdue', 'متأخرة'


class Invoice(models.Model):
    invoice_number = models.CharField(max_length=20, unique=True, verbose_name='رقم الفاتورة')
    invoice_type = models.CharField(max_length=10, choices=InvoiceType.choices, default=InvoiceType.RENT, verbose_name='نوع الفاتورة')
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='العميل')
    
    rent_start_date = models.DateField(null=True, blank=True,default=default_date, verbose_name='تاريخ بداية الإيجار')
    rent_end_date = models.DateField(null=True, blank=True, verbose_name='تاريخ نهاية الإيجار')
    
    sale_price = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='سعر البيع')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='الإجمالي')
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='الخصم')
    commission = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='العمولة')
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='المدفوع')
    remaining_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='المتبقي') 
    extra_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='رسوم اضافية')

    payment_method = models.ForeignKey(PaymentMethod, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='طريقة الدفع')
    identity_verified = models.BooleanField(default=True)
    identity_verified_return = models.BooleanField(default=False)   
    status = models.CharField(max_length=20, choices=InvoiceStatus.choices, default=InvoiceStatus.PENDING, verbose_name='حالة الفاتورة') 
    notes = models.TextField(blank=True,verbose_name='ملاحظات')
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        CustomUser, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='invoices', 
        verbose_name='منشئ الفاتورة'
    )
    class Meta:
        verbose_name = 'فاتورة'
        verbose_name_plural = 'الفواتير'
        ordering = ['-created_at']

    def __str__(self):
        return self.invoice_number

    @staticmethod
    def generate_invoice_number(created_at=None):
        from django.utils import timezone
        from datetime import datetime

        if created_at is None:
                created_at = timezone.now()

        if isinstance(created_at, str):
                created_at = datetime.strptime(created_at, '%Y-%m-%d')

        date_prefix = created_at.strftime('%Y-%m-%d')

        invoices = Invoice.objects.filter(
                created_at__date=date_prefix,
                invoice_number__startswith=f'{date_prefix}-'
        ).values_list('invoice_number', flat=True)

        last_number = 0

        for number in invoices:
                try:
                        sequence = int(number.rsplit('-', 1)[1])
                        last_number = max(last_number, sequence)
                except (ValueError, IndexError):
                        continue

        new_number = last_number + 1

        while True:
                invoice_number = f'{date_prefix}-{new_number:03d}'

                if not Invoice.objects.filter(
                        invoice_number=invoice_number
                ).exists():
                        return invoice_number

                new_number += 1
    @staticmethod
    def check_product_availability(product, start_date, end_date, exclude_invoice=None):

        if start_date > end_date:
            return False, "تاريخ البداية يجب أن يكون قبل تاريخ النهاية"
        
       
        
        invoices = Invoice.objects.filter(
            invoice_type=InvoiceType.RENT,
            status__in=[InvoiceStatus.PENDING, InvoiceStatus.PAID, InvoiceStatus.PARTIAL,InvoiceStatus.DELIVERED],
            items__product=product,
            rent_start_date__lt=end_date,
            rent_end_date__gt=start_date
        ).distinct()
        
        if exclude_invoice:
            invoices = invoices.exclude(id=exclude_invoice.id)
        
        if invoices.exists():
            conflicting_dates = []
            for invoice in invoices:
                conflicting_dates.append(f"{invoice.rent_start_date} إلى {invoice.rent_end_date}")
            
            return False, f"الفستان غير متاح في هذه الفترة. فاتورة موجودة من {', '.join(conflicting_dates)}"
        
        return True, "الفستان متاح"

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            self.invoice_number = self.generate_invoice_number(self.created_at)
        
        
       
        
        super().save(*args, **kwargs)

    def mark_as_paid(self):
        self.paid_amount = self.total_amount
        self.remaining_amount = 0
        self.status = InvoiceStatus.PAID
        self.save()

    def mark_as_cancelled(self):
        for item in self.items.all():
            item.product.status = Dstatus.AVAILABLE
            item.product.save()
        
        self.status = InvoiceStatus.CANCELLED
        self.save()
        
       
    def get_all_products(self):
        return [item.product for item in self.items.all()]

    def get_all_items(self):
        items = []
        for item in self.items.all():
            items.append({
                'product': item.product,
                'quantity': item.days or 1,
                'price': item.unit_price,
                'total': item.total_price
            })
        return items

    @property
    def is_overdue(self):
        if self.rent_end_date and self.status not in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED, InvoiceStatus.RECIEVED]:
            return timezone.now().date() > self.rent_end_date
        return False

    @property
    def get_total_with_commission(self):
        return self.total_amount + self.commission

    @property
    def customer_display_name(self):
        if self.customer:
            return self.customer.full_name
        return 'عميل غير مسجل'
    
    @property
    def rental_days(self):
        if self.rent_start_date and self.rent_end_date:
            return (self.rent_end_date - self.rent_start_date).days + 1
        return 0




class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)  
    days = models.IntegerField(default=0, verbose_name='عدد الأيام') 
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='سعر الوحدة')
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='الإجمالي')
    

        
    class Meta:
        verbose_name = 'بند فاتورة'
        verbose_name_plural = 'بنود الفاتورة'
    
    def save(self, *args, **kwargs):
        days = self.days if self.days > 0 else 1
        self.total_price = self.unit_price * days
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.product.name} × {self.days}"        




    def __str__(self):
        return f"{self.product.name if self.product else 'منتج غير محدد'} × {self.days}"

class Penalty(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='penalties')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=200)
    created_at = models.DateTimeField()
    payment = models.ForeignKey('CustomerPayment',on_delete=models.SET_NULL,null=True,blank=True,related_name='penalties')    
    class Meta:
        verbose_name = 'غرامة'
        verbose_name_plural = 'الغرامات'
    
    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.reason}: {self.amount}"    


class ExpenseCategory(models.Model):
    name = models.CharField(max_length=200, verbose_name='اسم الفئة')
    description = models.TextField(blank=True, null=True, verbose_name='الوصف')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'فئة مصروف'
        verbose_name_plural = 'فئات المصروفات'

    def __str__(self):
        return self.name

    @property
    def total_expenses(self):
        return self.expenses.aggregate(total=models.Sum('amount'))['total'] or 0


class Expense(models.Model):
    title = models.CharField(max_length=200, verbose_name='عنوان المصروف')
    amount = models.DecimalField(max_digits=15, decimal_places=0, verbose_name='المبلغ')
    expense_date = models.DateField(verbose_name='التاريخ')
    category = models.ForeignKey(ExpenseCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='expenses', verbose_name='الفئة')
    description = models.TextField(blank=True, null=True, verbose_name='الوصف')
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='سجّل بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مصروف'
        verbose_name_plural = 'المصروفات'
        ordering = ['-expense_date']

    def __str__(self):
        return f"{self.title} - {self.amount}"




def _month_start(d):
    return date(d.year, d.month, 1)


def _add_months(year, month, delta):
    total = (year * 12 + (month - 1)) + delta
    new_year = total // 12
    new_month = (total % 12) + 1
    return new_year, new_month


def _iter_months(start_d, end_d):
    curr_y, curr_m = start_d.year, start_d.month
    end_y, end_m = end_d.year, end_d.month
    while (curr_y, curr_m) <= (end_y, end_m):
        yield curr_y, curr_m
        curr_y, curr_m = _add_months(curr_y, curr_m, 1)



def _month_start(d):
    return date(d.year, d.month, 1)


def _add_months(year, month, delta):
    total = (year * 12 + (month - 1)) + delta
    new_year = total // 12
    new_month = (total % 12) + 1
    return new_year, new_month


def _iter_months(start_d, end_d):
    curr_y, curr_m = start_d.year, start_d.month
    end_y, end_m = end_d.year, end_d.month
    while (curr_y, curr_m) <= (end_y, end_m):
        yield curr_y, curr_m
        curr_y, curr_m = _add_months(curr_y, curr_m, 1)

class Employee(models.Model):
    PAYMENT_TYPE_CHOICES = [
        ('monthly', 'شهري'),
    ]

    STATUS_CHOICES = [
        ('active', 'نشط'),
        ('inactive', 'غير نشط'),
        ('on_leave', 'في إجازة'),
    ]

    full_name = models.CharField(max_length=200, verbose_name='الاسم الكامل')
    position = models.CharField(max_length=200, verbose_name='الوظيفة')
    phone = models.CharField(max_length=30, blank=True, null=True, verbose_name='الهاتف')

    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPE_CHOICES, verbose_name='نظام الدفع')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='الحالة')

    monthly_salary = models.DecimalField(max_digits=15, decimal_places=0, default=0, verbose_name='الراتب الشهري')
    expected_work_days = models.IntegerField(default=26, verbose_name='أيام العمل المتوقعة شهرياً')

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'موظف'
        verbose_name_plural = 'الموظفون'
        ordering = ['full_name']

    def __str__(self):
        return f"{self.full_name} - {self.position}"

    def _salary_history_key(self):
        return f"emp_salary_hist_{self.pk}"

    def _get_salary_history(self):
        if not self.pk:
            return []
        return cache.get(self._salary_history_key(), [])

    def _set_salary_history(self, history):
        if not self.pk:
            return
        cache.set(self._salary_history_key(), history, timeout=None)

    def _record_salary_snapshot(self, salary_val, effective_date=None):
        if not self.pk:
            return
        eff_date = effective_date or timezone.localdate()
        if isinstance(eff_date, str):
            eff_date = datetime.strptime(eff_date, '%Y-%m-%d').date()

        salary_dec = Decimal(str(salary_val or 0))
        history = self._get_salary_history()

        ym_key = f"{eff_date.year:04d}-{eff_date.month:02d}"
        updated = False
        for item in history:
            if item.get('ym') == ym_key:
                item['salary'] = str(salary_dec)
                updated = True
                break

        if not updated:
            history.append({'ym': ym_key, 'salary': str(salary_dec)})
            history.sort(key=lambda x: x['ym'])

        self._set_salary_history(history)

    def save(self, *args, **kwargs):
        old_salary = None
        if self.pk:
            old_salary = (
                Employee.objects
                .filter(pk=self.pk)
                .values_list('monthly_salary', flat=True)
                .first()
            )

        super().save(*args, **kwargs)

        new_salary = Decimal(str(self.monthly_salary or 0))
        history = self._get_salary_history()

        if not history:
            self._record_salary_snapshot(new_salary,effective_date='2026-10-01')
        elif old_salary is not None and Decimal(str(old_salary)) != new_salary:
            self._record_salary_snapshot(new_salary)

    def _salary_for_month(self, year, month):
        current_salary = Decimal(str(self.monthly_salary or 0))
        history = self._get_salary_history()
        if not history:
            return current_salary

        target_ym = f"{year:04d}-{month:02d}"
        matched = None
        for item in history:
            if item['ym'] <= target_ym:
                matched = Decimal(item['salary'])
            else:
                break

        return matched if matched is not None else current_salary

    def get_payment_type_display_ar(self):
        return dict(self.PAYMENT_TYPE_CHOICES).get(self.payment_type, self.payment_type)

    def _get_start_date(self):
        base_date = timezone.localdate(self.created_at) if self.created_at else timezone.localdate()
        earliest_candidates = [base_date]

        first_abs = self.absences.order_by('absence_date').values_list('absence_date', flat=True).first()
        if first_abs:
            earliest_candidates.append(first_abs)

        first_bonus = self.bonuses.order_by('bonus_date').values_list('bonus_date', flat=True).first()
        if first_bonus:
            earliest_candidates.append(first_bonus)

        first_pay = self.monthly_payments.order_by('payment_date').values_list('payment_date', flat=True).first()
        if first_pay:
            earliest_candidates.append(first_pay)

        return min(earliest_candidates)

    def build_monthly_ledger(self, as_of_date=None):
        if as_of_date is None:
            as_of_date = timezone.localdate()
        elif isinstance(as_of_date, str):
            as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()

        start_date = self._get_start_date()
        if _month_start(start_date) > _month_start(as_of_date):
            start_date = as_of_date

        absences_qs = self.absences.filter(
            record_type='absence',
            absence_date__lte=as_of_date
        )
        direct_advances_qs = self.absences.filter(
            record_type='advance',
            absence_date__lte=as_of_date
        ).exclude(reason__contains='[ADV_PAY_')

        bonuses_qs = self.bonuses.filter(
            bonus_date__lte=as_of_date
        )
        payments_qs = self.monthly_payments.filter(
            payment_date__lte=as_of_date
        ).order_by('payment_date', 'id')

        deductions_by_ym = {}
        for rec in absences_qs:
            key = (rec.absence_date.year, rec.absence_date.month)
            deductions_by_ym[key] = deductions_by_ym.get(key, Decimal('0')) + Decimal(rec.deduction_amount or 0)

        bonuses_by_ym = {}
        for bonus in bonuses_qs:
            key = (bonus.bonus_date.year, bonus.bonus_date.month)
            bonuses_by_ym[key] = bonuses_by_ym.get(key, Decimal('0')) + Decimal(bonus.amount or 0)

        advances_by_ym = {}
        for adv in direct_advances_qs:
            key = (adv.absence_date.year, adv.absence_date.month)
            advances_by_ym[key] = advances_by_ym.get(key, Decimal('0')) + Decimal(adv.deduction_amount or 0)

        payments_by_ym = {}
        total_paid_all = Decimal('0')
        for pay in payments_qs:
            amt = Decimal(pay.amount or 0)
            total_paid_all += amt
            key = (pay.payment_date.year, pay.payment_date.month)
            payments_by_ym[key] = payments_by_ym.get(key, Decimal('0')) + amt

        months = list(_iter_months(start_date, as_of_date))
        rows = []
        advance_pool = Decimal('0')
        pending_next_month_advance = Decimal('0')

        for y, m in months:
            base_salary = self._salary_for_month(y, m)
            deductions = deductions_by_ym.get((y, m), Decimal('0'))
            bonuses = bonuses_by_ym.get((y, m), Decimal('0'))

            advance_pool += pending_next_month_advance
            pending_next_month_advance = advances_by_ym.get((y, m), Decimal('0'))

            gross_net = base_salary - deductions + bonuses
            if gross_net < Decimal('0'):
                gross_net = Decimal('0')

            direct_adv_deducted = min(advance_pool, gross_net)
            advance_pool -= direct_adv_deducted
            net_after_direct_adv = gross_net - direct_adv_deducted

            rows.append({
                'year': y,
                'month': m,
                'month_label': f"{y}-{m:02d}",
                'base_salary': base_salary,
                'deductions': deductions,
                'bonuses': bonuses,
                'advance_deducted': direct_adv_deducted,
                'net_due': net_after_direct_adv,
                'paid_allocated': Decimal('0'),
                'remaining': net_after_direct_adv,
                'payments_in_month': payments_by_ym.get((y, m), Decimal('0')),
            })

        advance_pool += pending_next_month_advance

        overpayment_pool = Decimal('0')
        for row in rows:
            if overpayment_pool > Decimal('0') and row['remaining'] > Decimal('0'):
                used_from_overpayment = min(overpayment_pool, row['remaining'])
                row['advance_deducted'] += used_from_overpayment
                row['net_due'] -= used_from_overpayment
                row['remaining'] -= used_from_overpayment
                overpayment_pool -= used_from_overpayment

            available_cash = payments_by_ym.get((row['year'], row['month']), Decimal('0'))

            if available_cash > Decimal('0'):
                for prev_row in rows:
                    if prev_row['remaining'] <= Decimal('0') or available_cash <= Decimal('0'):
                        continue
                    if (prev_row['year'], prev_row['month']) > (row['year'], row['month']):
                        break
                    alloc = min(prev_row['remaining'], available_cash)
                    prev_row['paid_allocated'] += alloc
                    prev_row['remaining'] -= alloc
                    available_cash -= alloc

                if available_cash > Decimal('0'):
                    overpayment_pool += available_cash

        advance_pool += overpayment_pool

        total_base_salaries = sum((r['base_salary'] for r in rows), Decimal('0'))
        total_deductions_all = sum((r['deductions'] for r in rows), Decimal('0'))
        total_bonuses_all = sum((r['bonuses'] for r in rows), Decimal('0'))
        total_net_entitlements = sum((r['net_due'] for r in rows), Decimal('0'))
        total_remaining_due = sum((r['remaining'] for r in rows), Decimal('0'))

        curr_y, curr_m = as_of_date.year, as_of_date.month
        curr_row = next((r for r in rows if r['year'] == curr_y and r['month'] == curr_m), None)

        return {
            'rows': rows,
            'current_month_row': curr_row,
            'months_count': len(rows),
            'total_base_salaries': total_base_salaries,
            'total_deductions_all': total_deductions_all,
            'total_bonuses_all': total_bonuses_all,
            'total_net_entitlements': total_net_entitlements,
            'total_paid_all': total_paid_all,
            'total_remaining_due': max(total_remaining_due, Decimal('0')),
            'advance_balance': max(advance_pool, Decimal('0')),
        }

    @property
    def total_absence_deductions(self):
        today = timezone.localdate()
        return self.absences.filter(
            record_type='absence',
            absence_date__year=today.year,
            absence_date__month=today.month
        ).aggregate(total=models.Sum('deduction_amount'))['total'] or Decimal('0')

    @property
    def total_monthly_paid(self):
        return self.monthly_payments.aggregate(total=models.Sum('amount'))['total'] or Decimal('0')

    @property
    def total_monthly_bonuses(self):
        today = timezone.localdate()
        return self.bonuses.filter(
            bonus_date__year=today.year,
            bonus_date__month=today.month
        ).aggregate(total=models.Sum('amount'))['total'] or Decimal('0')

    @property
    def net_monthly_salary(self):
        net = (
            Decimal(self.monthly_salary or 0)
            - Decimal(self.total_absence_deductions or 0)
            + Decimal(self.total_monthly_bonuses or 0)
        )
        return max(net, Decimal('0'))

    @property
    def total_cumulative_entitlements(self):
        return self.build_monthly_ledger()['total_net_entitlements']

    @property
    def advance_balance(self):
        return self.build_monthly_ledger()['advance_balance']

    @property
    def monthly_remaining(self):
        return self.build_monthly_ledger()['total_remaining_due']

class AbsenceRecord(models.Model):
    RECORD_TYPE_CHOICES = [
        ('absence', 'غياب'),
        ('advance', 'سلفة'),
    ]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='absences', verbose_name='الموظف')
    record_type = models.CharField(
        max_length=20,
        choices=RECORD_TYPE_CHOICES,
        default='absence',
        verbose_name='نوع السجل'
    )
    absence_date = models.DateField(verbose_name='التاريخ')
    deduction_amount = models.DecimalField(max_digits=15, decimal_places=0, verbose_name='قيمة الخصم / السلفة')
    reason = models.CharField(max_length=200, blank=True, null=True, verbose_name='السبب / البيان')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تسجيل غياب أو سلفة'
        verbose_name_plural = 'سجل الغيابات والسلف'
        ordering = ['-absence_date']
        unique_together = ['employee', 'absence_date', 'record_type']

    def __str__(self):
        type_label = dict(self.RECORD_TYPE_CHOICES).get(self.record_type, self.record_type)
        return f"{self.employee.full_name} - {type_label} - {self.absence_date} - {self.deduction_amount}"


class MonthlySalaryPayment(models.Model):
    METHOD_CHOICES = [
        ('cash', 'نقداً'),
        ('bank_transfer', 'تحويل بنكي'),
        ('check', 'شيك'),
    ]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='monthly_payments', verbose_name='الموظف')
    amount = models.DecimalField(max_digits=15, decimal_places=0, verbose_name='المبلغ المدفوع')
    payment_date = models.DateField(verbose_name='تاريخ الدفع')
    payment_method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='cash', verbose_name='طريقة الدفع')
    receipt_number = models.CharField(max_length=200, unique=True, verbose_name='رقم الإيصال')
    notes = models.TextField(blank=True, null=True, verbose_name='ملاحظات')
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='تم بواسطة')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'دفعة راتب شهري'
        verbose_name_plural = 'مدفوعات الرواتب الشهرية'
        ordering = ['-payment_date']

    def __str__(self):
        return f"{self.employee.full_name} - {self.amount} - {self.receipt_number}"

    def save(self, *args, **kwargs):
        from core.models import ExpenseCategory, Expense

        is_new = self.pk is None
        paid_amount = Decimal(str(self.amount or 0))
        self.amount = paid_amount

        pay_date = self.payment_date
        if isinstance(pay_date, str):
            pay_date = datetime.strptime(pay_date, '%Y-%m-%d').date()
            self.payment_date = pay_date

        if not self.receipt_number:
            date_str = pay_date.strftime('%Y%m%d')
            last_payment = (
                MonthlySalaryPayment.objects
                .filter(receipt_number__startswith=date_str)
                .order_by('-id')
                .first()
            )
            if last_payment and last_payment.receipt_number:
                try:
                    last_num = int(last_payment.receipt_number[-4:])
                    new_num = last_num + 1
                except (ValueError, TypeError):
                    new_num = 1
            else:
                new_num = 1
            self.receipt_number = f"{date_str}{new_num:04d}"

        other_payments_total = Decimal('0')
        if not is_new:
            other_payments_total = (
                MonthlySalaryPayment.objects
                .filter(employee=self.employee)
                .exclude(pk=self.pk)
                .aggregate(total=models.Sum('amount'))['total'] or Decimal('0')
            )
        else:
            other_payments_total = (
                MonthlySalaryPayment.objects
                .filter(employee=self.employee)
                .aggregate(total=models.Sum('amount'))['total'] or Decimal('0')
            )

        ledger_before = self.employee.build_monthly_ledger(as_of_date=pay_date)
        net_entitlements_up_to_date = ledger_before['total_net_entitlements']
        remaining_before_this = max(net_entitlements_up_to_date - other_payments_total, Decimal('0'))
        overpayment_advance = max(paid_amount - remaining_before_this, Decimal('0'))

        super().save(*args, **kwargs)

        advance_tag = f"[ADV_PAY_{self.pk}]"
        existing_advance = AbsenceRecord.objects.filter(
            employee=self.employee,
            record_type='advance',
            reason__contains=advance_tag
        ).first()

        if overpayment_advance > Decimal('0'):
            same_day_advance = AbsenceRecord.objects.filter(
                employee=self.employee,
                absence_date=pay_date,
                record_type='advance'
            ).exclude(pk=existing_advance.pk if existing_advance else None).first()

            if existing_advance:
                existing_advance.absence_date = pay_date
                existing_advance.deduction_amount = overpayment_advance
                existing_advance.reason = f"سلفة فائض دفعة إيصال {self.receipt_number} {advance_tag}"
                existing_advance.save()
            elif same_day_advance:
                same_day_advance.deduction_amount = Decimal(same_day_advance.deduction_amount or 0) + overpayment_advance
                old_reason = same_day_advance.reason or ""
                if advance_tag not in old_reason:
                    same_day_advance.reason = f"{old_reason} | سلفة فائض دفعة إيصال {self.receipt_number} {advance_tag}".strip(" |")
                same_day_advance.save()
            else:
                AbsenceRecord.objects.create(
                    employee=self.employee,
                    record_type='advance',
                    absence_date=pay_date,
                    deduction_amount=overpayment_advance,
                    reason=f"سلفة فائض دفعة إيصال {self.receipt_number} {advance_tag}"
                )
        elif existing_advance:
            existing_advance.delete()

        receipt_marker = f"إيصال رقم {self.receipt_number}"
        existing_expense = Expense.objects.filter(description__contains=receipt_marker).first()
        category, _ = ExpenseCategory.objects.get_or_create(
             name='مرتبات',
             defaults={
         'description': 'مصروفات رواتب الموظفين',
         'is_active': True,
            })
        if is_new and not existing_expense and category:
            Expense.objects.create(
                title=f'صرف راتب شهري - {self.employee.full_name}',
                amount=paid_amount,
                expense_date=pay_date,
                category=category,
                description=f'تسديد راتب للموظف {self.employee.full_name} - {receipt_marker}',
                created_by=self.created_by
            )
        elif existing_expense:
            existing_expense.amount = paid_amount
            existing_expense.expense_date = pay_date
            existing_expense.title = f'صرف راتب شهري - {self.employee.full_name}'
            existing_expense.description = f'تسديد راتب للموظف {self.employee.full_name} - {receipt_marker}'
            existing_expense.save()
    def get_method_display_ar(self):
        return dict(self.METHOD_CHOICES).get(self.payment_method, self.payment_method)




class EmployeeBonus(models.Model):
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name='bonuses',
        verbose_name='الموظف'
    )
    amount = models.DecimalField(
        max_digits=15,
        decimal_places=0,
        verbose_name='قيمة المكافأة'
    )
    bonus_date = models.DateField(verbose_name='تاريخ المكافأة')
    reason = models.CharField(
        max_length=255,
        verbose_name='سبب المكافأة'
    )
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مكافأة موظف'
        verbose_name_plural = 'مكافآت الموظفين'
        ordering = ['-bonus_date']

    def __str__(self):
        return f"{self.employee.full_name} - {self.amount}"            

    
class ProductOldRevenue(models.Model):
    product = models.ForeignKey(
        'Product',
        on_delete=models.CASCADE,
        verbose_name='الفستان',
        related_name='old_revenues'
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='المبلغ')
    date = models.DateField(verbose_name='التاريخ')
    notes = models.TextField(blank=True, verbose_name='ملاحظات')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'إيراد قديم للفستان'
        verbose_name_plural = 'الإيرادات القديمة للفستان'
        ordering = ['-date']

    def __str__(self):
        return f"{self.product.name} - {self.amount} - {self.date}"



