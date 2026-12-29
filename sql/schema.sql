-- PostgreSQL is the source of truth. Its constraints, not Python, make double booking impossible.

CREATE TABLE customers (
    id          int PRIMARY KEY,
    name        text NOT NULL,
    phone       text NOT NULL,
    do_not_call boolean NOT NULL DEFAULT false
);

CREATE TABLE technicians (
    id   int PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE slots (
    id text PRIMARY KEY            -- '09-11', '11-13', '14-16', '16-18'
);

-- One repair job. Waiting-list customers have a visit but no booking yet.
CREATE TABLE visits (
    id          int PRIMARY KEY,
    customer_id int NOT NULL REFERENCES customers,
    visit_date  date NOT NULL,
    appliance   text,
    problem     text,
    landmark    text,
    call_status text NOT NULL DEFAULT 'pending'
        CHECK (call_status IN ('pending', 'in_call', 'human', 'done'))
);

-- A visit's place in the schedule: which technician, which slot.
CREATE TABLE bookings (
    id            int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    visit_id      int  NOT NULL REFERENCES visits,
    technician_id int  NOT NULL REFERENCES technicians,
    visit_date    date NOT NULL,
    slot_id       text NOT NULL REFERENCES slots,
    status        text NOT NULL CHECK (status IN ('held', 'confirmed', 'cancelled')),
    reason        text NOT NULL,   -- one-line reason shown on the schedule board
    updated_at    timestamptz NOT NULL DEFAULT now()
);

-- A technician can have one active booking per slot. Cancelled rows are ignored, so the slot is free again.
CREATE UNIQUE INDEX one_booking_per_technician_slot
    ON bookings (technician_id, visit_date, slot_id) WHERE status IN ('held', 'confirmed');

-- A visit can be in only one place in the schedule.
CREATE UNIQUE INDEX one_active_booking_per_visit
    ON bookings (visit_id) WHERE status IN ('held', 'confirmed');

CREATE TABLE waiting_list (
    visit_id       int PRIMARY KEY REFERENCES visits,
    priority       int NOT NULL,   -- 1 is called first
    preferred_slot text REFERENCES slots,
    status         text NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'offered', 'booked', 'declined', 'no_answer', 'human', 'skipped_do_not_call'))
);

-- Every key press, sentence, silence and wrong key.
CREATE TABLE call_responses (
    id         int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    call_id    text NOT NULL,
    visit_id   int  NOT NULL REFERENCES visits,
    attempt    int  NOT NULL,      -- which dial this was
    kind       text NOT NULL CHECK (kind IN ('key', 'text', 'no_answer')),
    raw        text,
    meaning    text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE human_queue (
    id          int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    call_id     text NOT NULL UNIQUE,  -- also the LangGraph thread to resume
    visit_id    int  NOT NULL REFERENCES visits,
    priority    text NOT NULL CHECK (priority IN ('urgent', 'normal')),
    reason      text NOT NULL,
    status      text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    resolution  text,
    created_at  timestamptz NOT NULL DEFAULT now()
);
