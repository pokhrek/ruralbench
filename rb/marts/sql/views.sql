-- Data Studio reads only these views (DS-2).
CREATE OR REPLACE VIEW rb_mart.v_hospital_summary AS SELECT * FROM rb_mart.hospital_summary;
CREATE OR REPLACE VIEW rb_mart.v_hospital_measure AS
  SELECT m.*, h.name AS hospital_name, h.county, h.city, h.hospital_type, h.critical_access, h.rural_emergency
  FROM rb_mart.hospital_measure m JOIN rb_mart.hospital_summary h USING (facility_id)
  WHERE m.show_on_page;
CREATE OR REPLACE VIEW rb_mart.v_last_load AS SELECT * FROM rb_mart.last_load;
CREATE OR REPLACE VIEW rb_mart.v_hospital_finance AS
  SELECT f.*, h.name AS hospital_name, h.county, h.city, h.hospital_type FROM rb_mart.hospital_finance f
  JOIN rb_mart.hospital_summary h USING (facility_id);
CREATE OR REPLACE VIEW rb_mart.v_drg AS
  SELECT d.*, h.name AS hospital_name, h.county, h.city, h.hospital_type FROM rb_mart.hospital_drg d
  JOIN rb_mart.hospital_summary h USING (facility_id);
