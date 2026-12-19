begin;

create table training.performed_item_substitution (
    id              bigserial primary key,
    session_id      bigint not null references training.performed_session(id) on delete cascade,
    planned_item_id bigint not null references training.planned_item(id),
    exercise_id     bigint not null references training.exercise(id),
    reason          text,
    chosen_at       timestamptz not null default now(),
    unique (session_id, planned_item_id)
);

comment on table training.performed_item_substitution is
    'Zamiennik wybrany dla pozycji planu w jednej sesji (stan karty). Serie nadal niosą '
    'substituted_from_exercise_id — to one są historią.';

create function training.guard_closed_substitution() returns trigger as $guard$
declare
    is_closed boolean;
begin
    select closed_at is not null into is_closed
      from training.performed_session
     where id = coalesce(new.session_id, old.session_id);

    if is_closed then
        raise exception
            'sesja % jest zamknieta: podmiany cwiczen sa juz nieedytowalne',
            coalesce(new.session_id, old.session_id);
    end if;

    return coalesce(new, old);
end;
$guard$ language plpgsql;

create trigger guard_closed_substitution
    before insert or update or delete on training.performed_item_substitution
    for each row execute function training.guard_closed_substitution();

commit;
