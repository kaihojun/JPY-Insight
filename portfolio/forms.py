from decimal import Decimal

from django import forms
from django.utils import timezone
import re
from decimal import Decimal

from .models import Transaction


class CommaAmountInput(forms.TextInput):

    def value_from_datadict(self, data, files, name):

        value = super().value_from_datadict(
            data, files, name
        )

        if isinstance(value, str):

            value = value.strip()

            if re.fullmatch(r"[0-9]{1,3}(,[0-9]{3})+", value):
                value = value.replace(",", "")

        return value


class TransactionForm(forms.ModelForm):

    class Meta:

        model = Transaction

        fields = [
            "transaction_type",
            "amount_jpy",
            "rate",
            "traded_at"
        ]

        labels = {
            "transaction_type": "거래 유형",
            "amount_jpy": "거래 엔화 수량",
            "rate": "거래 환율 (100엔 기준)",
            "traded_at": "거래 일시"
        }

        widgets = {
            "transaction_type": forms.RadioSelect(
                attrs={
                    "class": "pf-choice-input"
                }
            ),

            "amount_jpy": CommaAmountInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "예: 100,000",
                    "inputmode": "numeric",
                    "autocomplete": "off",
                    "maxlength": "19"
                }
            ),

            "rate": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "예: 900.0000",
                    "min": "0.0001",
                    "step": "0.0001"
                }
            ),

            "traded_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M:%S",
                attrs={
                    "class": "form-control",
                    "type": "datetime-local",
                    "step": "1"
                }
            )
        }

        help_texts = {
            "amount_jpy": (
                "거래한 엔화 수량을 입력하세요."
            ),
            "rate": (
                "100엔당 원화 환율을 입력하세요."
            ),
            "traded_at": (
                "한국 시간 기준 실제 거래 일시를 입력하세요."
            )
        }

        error_messages = {
            "transaction_type": {
                "required": "거래 유형을 선택해 주세요.",
                "invalid_choice": "올바른 거래 유형을 선택해 주세요."
            },

            "amount_jpy": {
                "required": "거래 엔화 수량을 입력해 주세요.",
                "invalid": "올바른 숫자를 입력해 주세요.",
                "max_digits": "엔화 수량은 최대 15자리까지 입력할 수 있습니다.",
                "max_decimal_places": "엔화 수량은 정수로 입력해 주세요."
            },

            "rate": {
                "required": "거래 환율을 입력해 주세요.",
                "invalid": "올바른 환율을 입력해 주세요.",
                "max_digits": "환율의 입력 가능 자릿수를 초과했습니다.",
                "max_decimal_places": "환율은 소수점 4자리까지 입력할 수 있습니다."
            },

            "traded_at": {
                "required": "거래 일시를 입력해 주세요.",
                "invalid": "올바른 날짜와 시간을 입력해 주세요."
            }
        }


    # 신규 거래 등록 시 기본 거래 일시 설정
    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["transaction_type"].choices = (
            Transaction.TransactionType.choices
        )

        if not self.is_bound and not self.instance.pk:

            self.initial.setdefault(
                "traded_at",
                timezone.localtime(
                    timezone.now()
                ).replace(microsecond=0)
            )


    # 엔화 수량 검증
    def clean_amount_jpy(self):

        amount_jpy = self.cleaned_data["amount_jpy"]

        if amount_jpy <= Decimal("0"):

            raise forms.ValidationError(
                "거래 엔화 수량은 0보다 커야 합니다."
            )

        return amount_jpy


    # 거래 환율 검증
    def clean_rate(self):

        rate = self.cleaned_data["rate"]

        if rate <= Decimal("0"):

            raise forms.ValidationError(
                "거래 환율은 0보다 커야 합니다."
            )

        return rate


    # 거래 일시 검증
    def clean_traded_at(self):

        traded_at = self.cleaned_data["traded_at"]

        if traded_at > timezone.now():

            raise forms.ValidationError(
                "미래의 거래 일시는 입력할 수 없습니다."
            )

        return traded_at