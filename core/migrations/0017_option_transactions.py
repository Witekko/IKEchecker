from django.db import migrations, models


def reclassify_option_premiums(apps, schema_editor):
    """Opcje zaimportowane wcześniej trafiły do typu OTHER i pod spółkę bazową."""
    Transaction = apps.get_model('core', 'Transaction')
    count = Transaction.objects.filter(
        type='OTHER', comment__startswith='option_instrument:',
    ).update(type='OPTION', asset=None)
    if count:
        print(f"\n  [option_transactions] {count} option premiums reclassified")


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0016_dividend_events'),
    ]

    operations = [
        migrations.AlterField(
            model_name='transaction',
            name='type',
            field=models.CharField(choices=[('BUY', 'Buy'), ('SELL', 'Sell'), ('CLOSE', 'Close Position'), ('DEPOSIT', 'Deposit'), ('WITHDRAWAL', 'Withdrawal'), ('DIVIDEND', 'Dividend'), ('TAX', 'Tax'), ('FEE', 'Fee'), ('OPTION', 'Option premium'), ('OTHER', 'Other')], max_length=20),
        ),
        migrations.RunPython(reclassify_option_premiums, migrations.RunPython.noop),
    ]
