# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from lxml.etree import XML

from odoo import fields

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class TestVatReportsCommon(AccountTestInvoicingCommon):
    @classmethod
    @AccountTestInvoicingCommon.setup_country("be")
    def setUpClass(cls):
        super().setUpClass()

    def _get_tax(self):
        raise NotImplementedError()

    def _create_test_data(self, invoice_tax):
        company = self.env.company
        company.partner_id.write({"vat": "PT999999990"})
        self.partner = self.env["res.partner"].create(
            {
                "name": "dummy customer",
                "vat": "BE0477472701",
            }
        )
        invoice = self._create_test_invoice(invoice_tax)
        invoice.action_post()

    def _create_test_invoice(self, invoice_tax):
        return self.init_invoice(
            "out_invoice",
            partner=self.partner,
            invoice_date=fields.Date.today(),
            amounts=[450.0],
            taxes=invoice_tax,
        )

    def _get_xml_from_report_action(self, report_action):
        report = self.env["ir.actions.report"]._get_report_from_name(
            report_action["report_name"]
        )
        report_result = report._render(
            report, report_action["context"]["active_ids"][0], {}
        )
        return XML(report_result[0])
