import re
with open('src/engine/rights_intelligence.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace Future check
old_future = '''    if best.window_start and best.window_start > today:
        # Future rights — check if brief window overlaps
        if window_start_requested is None or window_start_requested < best.window_start:
            return RightsEvaluation(
                title_id=title_id,
                title_name=title_name,
                resolution_state=ResolutionState.FUTURE,
                resolution_reason=(
                    f"Rights don't start until {best.window_start} "
                    f"(requested from {window_start_requested}, contract {best.crm_contract_no})"
                ),
                crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
                rights_record_id=best.id,
                rights_data_version=rights_data_version,
            )'''
new_future = '''    if best.window_start and best.window_start > today:
        # Future rights — check if brief window overlaps
        if window_start_requested is None or window_start_requested < best.window_start:
            if future_availability_ok:
                return RightsEvaluation(
                    title_id=title_id,
                    title_name=title_name,
                    resolution_state=ResolutionState.AVAILABLE,
                    resolution_reason=(
                        f"Rights start in the future on {best.window_start} "
                        f"(requested from {window_start_requested}, contract {best.crm_contract_no})"
                    ),
                    crm_contract_no=best.crm_contract_no,
                    price=getattr(best, 'price', None),
                    currency=getattr(best, 'currency', None),
                    rights_record_id=best.id,
                    rights_data_version=rights_data_version,
                )
            else:
                return RightsEvaluation(
                    title_id=title_id,
                    title_name=title_name,
                    resolution_state=ResolutionState.FUTURE,
                    resolution_reason=(
                        f"Rights don't start until {best.window_start} "
                        f"(requested from {window_start_requested}, contract {best.crm_contract_no})"
                    ),
                    crm_contract_no=best.crm_contract_no,
                    price=getattr(best, 'price', None),
                    currency=getattr(best, 'currency', None),
                    rights_record_id=best.id,
                    rights_data_version=rights_data_version,
                )'''
content = content.replace(old_future, new_future)

# Replace Expiry check
old_expiry = '''    if best.window_end and best.window_end < today:
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.EXPIRED,
            resolution_reason=(
                f"Rights window expired on {best.window_end} "
                f"(contract {best.crm_contract_no})"
            ),
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_data_version=rights_data_version,
        )'''
new_expiry = '''    # Check if rights are expiring soon (while still active)
    if best.window_end and best.window_end >= today and expiry_soon_days > 0:
        if (best.window_end - today).days <= expiry_soon_days:
            # Note: There's no EXPIRING_SOON ResolutionState right now, it returns AVAILABLE
            # but we could augment the reason. We just leave it as AVAILABLE for now as requested
            pass

    if best.window_end and best.window_end < today:
        return RightsEvaluation(
            title_id=title_id,
            title_name=title_name,
            resolution_state=ResolutionState.EXPIRED,
            resolution_reason=(
                f"Rights window expired on {best.window_end} "
                f"(contract {best.crm_contract_no})"
            ),
            crm_contract_no=best.crm_contract_no,
            price=getattr(best, 'price', None),
            currency=getattr(best, 'currency', None),
            rights_record_id=best.id,
            rights_data_version=rights_data_version,
        )'''
content = content.replace(old_expiry, new_expiry)

with open('src/engine/rights_intelligence.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Patch timing applied successfully')
