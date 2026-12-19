begin;

alter table training.performed_item_feedback
    add column if not exists note text;

-- Stary warunek „pusty wiersz nie ma po co istnieć” znał tylko ból i wysiłek;
-- sama notatka też jest treścią. Nazwa warunku pochodzi z automatu, więc szukamy po treści.
do $$
declare
    nazwa text;
begin
    for nazwa in
        select conname
          from pg_constraint
         where conrelid = 'training.performed_item_feedback'::regclass
           and contype = 'c'
           and pg_get_constraintdef(oid) like '%pain_note IS NOT NULL%'
           and pg_get_constraintdef(oid) not like '%note IS NOT NULL) OR (pain_note%'
           and pg_get_constraintdef(oid) not like '%(note IS NOT NULL)%'
    loop
        execute format('alter table training.performed_item_feedback drop constraint %I', nazwa);
    end loop;

    if not exists (
        select 1 from pg_constraint
         where conrelid = 'training.performed_item_feedback'::regclass
           and conname = 'performed_item_feedback_niepusty'
    ) then
        alter table training.performed_item_feedback
            add constraint performed_item_feedback_niepusty
            check (pain_note is not null or effort is not null or note is not null);
    end if;
end
$$;

comment on column training.performed_item_feedback.note is
    'Wolna notatka do ćwiczenia z chwili treningu (przemyślenia, technika). Ból osobno: pain_note.';

commit;
