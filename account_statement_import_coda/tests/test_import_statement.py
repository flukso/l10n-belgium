# Copyright 2015-2016 ACSONE SA/NV (<http://acsone.eu>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

import base64

from markupsafe import Markup

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase
from odoo.tools import float_compare
from odoo.tools.misc import file_open


class TestCodaFile(TransactionCase):
    """Tests for import bank statement coda file format
    (account.statement.import)
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        bank_account = cls.env["res.partner.bank"].create(
            {
                "account_number": "BE46737018594236",
                "bank_bic": "KREDBEBB",
                "bank_name": "Test Bank",
                "partner_id": cls.company.partner_id.id,
                "company_id": cls.company.id,
            }
        )
        eur = cls.env.ref("base.EUR")
        eur.write({"active": True})
        journal_vals = {
            "name": "Bank Journal - (test coda)",
            "code": "TBNK",
            "type": "bank",
            "bank_account_id": bank_account.id,
            "company_id": cls.company.id,
        }
        if cls.company.currency_id != eur:
            # coda files are in EUR
            journal_vals.update({"currency_id": eur.id})
        cls.journal = cls.env["account.journal"].create(journal_vals)
        cls.statement_import_model = cls.env["account.statement.import"]
        cls.bank_statement_model = cls.env["account.bank.statement"]
        cls.bank_statement_line_model = cls.env["account.bank.statement.line"]
        with file_open(
            "account_statement_import_coda/test_coda_file/"
            "Ontvangen_CODA.2012-01-11-18.59.15.txt",
            "rb",
        ) as coda_file:
            cls.coda_file = base64.b64encode(coda_file.read()).decode()

    def test_coda_file_import(self):
        bank_statement_import = self.statement_import_model.create(
            {
                "statement_file": self.coda_file,
                "statement_filename": "Coda test file",
            }
        )
        bank_statement_import.import_file_button()
        bank_st_record = self.bank_statement_model.search([("name", "=", "2012/135")])[
            0
        ]
        self.assertEqual(
            float_compare(bank_st_record.balance_start, 11812.70, precision_digits=2),
            0,
        )
        self.assertEqual(
            float_compare(
                bank_st_record.balance_end_real, 13646.05, precision_digits=2
            ),
            0,
        )

        # check the note
        self.assertEqual(
            Markup(
                "<p>Counter Party: PARTNER 2\n"
                "Counter Party Account: BE61310126985517\n"
                "Communication: +++240/2838/42818+++ "
                "001PARTNER 2MOLENSTRAAT 60 9340 LEDE</p>"
            ),
            bank_st_record.line_ids[1].narration,
            "The note should contain informations on the counter part "
            "but also the communication for the information records that "
            "refer the movement record",
        )

    def _import_coda_file(self):
        wizard = self.statement_import_model.create(
            {
                "statement_file": self.coda_file,
                "statement_filename": "Coda test file",
            }
        )
        return wizard.import_file_button()

    def _journal_lines(self):
        return self.bank_statement_line_model.search(
            [("journal_id", "=", self.journal.id)]
        )

    def test_coda_file_import_twice(self):
        self._import_coda_file()
        lines = self._journal_lines()
        self.assertTrue(lines)
        self.assertTrue(all(lines.mapped("unique_import_id")))
        self.assertEqual(
            len(lines), len(set(lines.mapped("unique_import_id")))
        )
        with self.assertRaisesRegex(UserError, "already imported"):
            self._import_coda_file()
        # The second import must not create any new statement line
        self.assertEqual(self._journal_lines(), lines)

    def test_coda_file_import_lines(self):
        self._import_coda_file()
        statement = self.bank_statement_model.search(
            [("journal_id", "=", self.journal.id)]
        )
        self.assertEqual(len(statement), 1)
        self.assertEqual(statement.name, "2012/135")
        # Globalisation records are not imported, only their details
        self.assertEqual(len(statement.line_ids), 7)
        # The sample file's movements do not add up to its closing balance,
        # so only the sum of the imported movements is checked
        self.assertAlmostEqual(
            sum(statement.line_ids.mapped("amount")), 1715.11, places=2
        )
        for line in statement.line_ids:
            self.assertTrue(
                line.unique_import_id.startswith(
                    f"BE46737018594236-{self.journal.id}-"
                ),
                line.unique_import_id,
            )

    def test_get_acc_number_suffix(self):
        """A CODA file holding only the end of the account number is matched
        to the full number of the bank journal"""
        wizard = self.statement_import_model
        self.assertEqual(wizard._get_acc_number("737018594236"), "BE46737018594236")
        self.assertEqual(wizard._get_acc_number("000000000000"), "000000000000")
        self.assertFalse(wizard._get_acc_number(None))

    def test_not_a_coda_file(self):
        wizard = self.statement_import_model
        self.assertFalse(wizard._check_coda(b"not a coda file"))
