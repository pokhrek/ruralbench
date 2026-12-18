-- Data Studio reads only these views (DS-2).
CREATE OR REPLACE VIEW rb_mart.v_hospital_summary AS SELECT * FROM rb_mart.hospital_summary;
CREATE OR REPLACE VIEW rb_mart.v_hospital_measure AS
  SELECT m.*, h.name AS hospital_name, h.county, h.city, h.hospital_type, h.critical_access, h.rural_emergency
  FROM rb_mart.hospital_measure m JOIN rb_mart.hospital_summary h USING (facility_id)
  WHERE m.show_on_page;
CREATE OR REPLACE VIEW rb_mart.v_last_load AS SELECT * FROM rb_mart.last_load;
