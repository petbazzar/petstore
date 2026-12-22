ORDER_ITEMS_JOIN = """
    LEFT JOIN LATERAL (
        SELECT COALESCE(jsonb_agg(to_jsonb(oi) || jsonb_build_object(
            'cancelled_quantity', cancellations.quantity,
            'remaining_quantity', oi.quantity - cancellations.quantity,
            'remaining_line_total_inr', oi.line_total_inr - oi.unit_price_inr * cancellations.quantity,
            'cancellations', cancellations.history
        ) ORDER BY oi.id), '[]'::jsonb) AS items
        FROM order_items oi
        CROSS JOIN LATERAL (
            SELECT COALESCE(SUM(c.quantity), 0) AS quantity,
                   COALESCE(jsonb_agg(jsonb_build_object(
                       'id', c.id,
                       'quantity', c.quantity,
                       'reason', c.reason,
                       'item_deduction_inr', oi.unit_price_inr * c.quantity,
                       'delivery_charge_waived_inr', c.delivery_charge_waived_inr,
                       'created_at', c.created_at
                   ) ORDER BY c.id), '[]'::jsonb) AS history
            FROM order_item_cancellations c
            WHERE c.order_item_id = oi.id
        ) cancellations
        WHERE oi.order_id = o.id
    ) order_lines ON TRUE
"""
