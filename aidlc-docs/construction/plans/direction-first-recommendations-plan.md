# Direction-first recommendations

**Revision note, Dec 16.** The earlier credit preference below is superseded by the [U01 credit rules](../u01/functional-design/business-rules.md#credit-shortfalls-and-topic-matches). Both bounds are mandatory for active timetables.

The existing CourseCompass application should prioritize an explicitly stated course direction. The automatically generated timetable uses course and section evidence. When related options fall short of the desired credit load, it reports the gap or the enrollment conditions the student can review. Existing scheduling constraints and manually selected courses retain their meaning.

- [x] Reproduce the Spring 2027 ECE case through the current catalog and planner.
- [x] Preserve official section topics and display the selected topic in the timetable, alternatives, and course details.
- [x] Normalize broad chip-design requests and filter automatic recommendations using the title and description of the relevant offering.
- [x] Prefer the requested credit range among relevant offerings and keep eligibility, meeting conflicts, and explicit restrictions enforced.
- [x] Verify both the no-eligibility and confirmed-eligibility paths with the Cornell ECE data.
- [x] Run the repository tests and lint checks, including the regression for the specific section and credit shortfall.

## Enrollment conditions follow-up

- [x] Treat prerequisites, corequisites, and published enrollment notes from Cornell's roster as planning advisories. Preserve course and section notes for review before registration.
- [x] Verify the live ECE planner can recommend matching courses without eligibility attestations.
