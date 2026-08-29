import sys

with open("src/scripts/seed_mock_rights.py", "r") as f:
    content = f.read()

# I will replace the RightsUnit instantiation to include more fields.
new_inst = """
                    unit = RightsUnit(
                        title_id=title.id,
                        contract_id=contract_id,
                        territory_id=terr.id,
                        rights_type_id=r_type.id,
                        window_type=window_type,
                        valid_from=v_from,
                        valid_to=v_to,
                        exclusivity=is_exclusive,
                        language=language,
                        price=price,
                        currency="USD",
                        data_type="Estimated - Mock/Development",
                        status="Active",
                        duration_years=(v_to.year - v_from.year) or 1,
                        holdback_days=30 if is_exclusive else 0,
                        licensee_type="Test Licensee",
                        licensee_company_id="COMP-{title.id}"
                    )
"""

content = content.replace("""
                    unit = RightsUnit(
                        title_id=title.id,
                        contract_id=contract_id,
                        territory_id=terr.id,
                        rights_type_id=r_type.id,
                        window_type=window_type,
                        valid_from=v_from,
                        valid_to=v_to,
                        exclusivity=is_exclusive,
                        language=language,
                        price=price,
                        currency="USD",
                        data_type="Estimated - Mock/Development",
                        status="Active"
                    )""", new_inst)

with open("src/scripts/seed_mock_rights.py", "w") as f:
    f.write(content)
