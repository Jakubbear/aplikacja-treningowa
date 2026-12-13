begin;
insert into training.exercise (slug, name, equipment, default_bar_weight_kg, measure)
values
    ('rotacja-zewnetrzna-guma', 'Rotacja zewnętrzna z gumą', 'guma', 0, 'reps'),
    ('rotacja-wewnetrzna-guma', 'Rotacja wewnętrzna z gumą', 'guma', 0, 'reps'),
    ('unoszenie-t', 'Unoszenie T', null, 0, 'reps'),
    ('unoszenie-y', 'Unoszenie Y', null, 0, 'reps'),
    ('przysiad-bulgarski', 'Przysiad bułgarski', 'ławka', 0, 'reps'),
    ('most-biodrowy', 'Most biodrowy', null, 0, 'reps'),
    ('dead-bug', 'Dead bug', null, 0, 'reps')
on conflict (slug) do nothing;

insert into training.exercise_alias (alias, exercise_id)
select lower(name), id from training.exercise
where slug in ('rotacja-zewnetrzna-guma', 'rotacja-wewnetrzna-guma',
               'unoszenie-t', 'unoszenie-y', 'przysiad-bulgarski', 'most-biodrowy', 'dead-bug')
on conflict (alias) do nothing;
commit;
