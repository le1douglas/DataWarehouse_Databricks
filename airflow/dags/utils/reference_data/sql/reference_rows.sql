-- every row of a reference model of dw_silver, every column, for a webapp to read
-- - :reference: the model, such as ref_rooms, a bound parameter named as a table by identifier()
-- - no order: a table keeps none, the webapp orders by a column of its own, such as record_index
-- - every column, whatever the model: one query for every ref_ model
select *
from identifier('dw_silver.' || :reference)
