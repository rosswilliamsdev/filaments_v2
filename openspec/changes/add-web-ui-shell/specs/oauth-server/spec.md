# Spec Delta

## MODIFIED Requirements

### Requirement: Login page with lockout
The login page SHALL sign the user in with their Django username and password and work on a phone screen. After 10 failed sign-in attempts from one IP address, further attempts from that address SHALL be refused for 5 minutes after the most recent failure, with the message "Too many failed sign-ins. Try again in a few minutes.", even when the password is correct. Each attempt SHALL be counted before the password is checked, so concurrent attempts cannot exceed the limit, and each refused attempt SHALL restart the 5 minutes. A successful sign-in SHALL clear that address's count. The count SHALL be shared across all server workers. A request without a client address SHALL still be handled (counted under a shared placeholder address), never fail with a server error. A direct sign-in without a `next` destination SHALL land on the web UI at `/`. Failed and refused attempts SHALL be logged with the IP address and username, never the password.

#### Scenario: Tenth failure locks
- **WHEN** an address fails to sign in 10 times
- **THEN** the next attempt from it, even with the correct password, is refused with the lockout message

#### Scenario: Lockout expires
- **WHEN** 5 minutes pass after the last failure
- **THEN** that address can sign in again

#### Scenario: Guessing while locked keeps it locked
- **WHEN** a locked-out address keeps trying
- **THEN** each attempt is refused and restarts the 5 minutes

#### Scenario: Other addresses unaffected
- **WHEN** one address is locked out
- **THEN** sign-in from another address still works

#### Scenario: Success clears the count
- **WHEN** an address fails 9 times and then signs in successfully
- **THEN** its count resets to zero

#### Scenario: Password never logged
- **WHEN** a sign-in fails
- **THEN** the log names the address and username but not the password

#### Scenario: Direct sign-in lands on the web UI
- **WHEN** the user signs in at `/accounts/login/` without a `next` destination
- **THEN** they are redirected to `/`

#### Scenario: Claude's sign-in still returns to Claude
- **WHEN** the user signs in during Claude's connector setup (with `next` set to the authorization request)
- **THEN** they are returned to the authorization request, not the web UI
