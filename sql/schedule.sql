-- Tomorrow's schedule by technician. Only 'confirmed' rows are dispatched.
SELECT t.name AS technician, b.slot_id AS slot, c.name AS customer,
       v.appliance, v.problem, v.landmark, b.reason
FROM bookings b
JOIN technicians t ON t.id = b.technician_id
JOIN visits v      ON v.id = b.visit_id
JOIN customers c   ON c.id = v.customer_id
WHERE b.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
  AND b.status = 'confirmed'
ORDER BY t.name, b.slot_id;
