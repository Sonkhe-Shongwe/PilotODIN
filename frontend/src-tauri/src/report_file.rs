//! Verified report publication using the same destination guards as dataset export.
use crate::publication_boundary::{self as boundary, DestinationPins, Stamp};
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::time::SystemTime;

fn guard(message: String) -> io::Error {
    io::Error::new(io::ErrorKind::PermissionDenied, message)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Existing {
    identity: Stamp,
    size: u64,
    modified: SystemTime,
}

fn existing(path: &Path, extension: &str) -> io::Result<Option<Existing>> {
    match fs::symlink_metadata(path) {
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error),
        Ok(_) => {}
    }
    let mut file = boundary::open_named(path).map_err(guard)?;
    let identity = boundary::stamp(&file).map_err(guard)?;
    if identity.links != 1 {
        return Err(guard("Report destination has another file alias".into()));
    }
    let info = file.metadata()?;
    let mut header = [0u8; 15];
    let signature_len = if extension == "pdf" { 5 } else { 15 };
    file.read_exact(&mut header[..signature_len])
        .map_err(|_| guard("Existing destination is not a matching report".into()))?;
    if (extension == "pdf" && &header[..5] != b"%PDF-")
        || (extension == "html" && !header.eq_ignore_ascii_case(b"<!doctype html>")) {
        return Err(guard("Existing destination is not a matching report".into()));
    }
    let result = Existing { identity, size: info.len(), modified: info.modified()? };
    boundary::identity_at(path, identity, 1).map_err(guard)?;
    Ok(Some(result))
}

/// Capture the selected destination before explicit replacement consent. Keep
/// directory handles and the observed target identity through final publication.
/// This is application-level protection, not an OS-wide atomic confinement claim.
pub(crate) struct ReportDestination {
    path: PathBuf,
    extension: String,
    pins: DestinationPins,
    previous: Option<Existing>,
}

impl ReportDestination {
    pub(crate) fn admit(path: &Path, extension: &str, allowed: &[PathBuf],
        protected: &[PathBuf]) -> io::Result<Self> {
        if !matches!(extension, "pdf" | "html") {
            return Err(guard("Choose a PDF or HTML report format".into()));
        }
        let pins = boundary::admit_destination(path, extension, allowed, protected)
            .map_err(guard)?;
        let previous = existing(path, extension)?;
        pins.verify().map_err(guard)?;
        Ok(Self { path: path.to_owned(), extension: extension.to_owned(), pins, previous })
    }
    pub(crate) fn needs_confirmation(&self) -> bool { self.previous.is_some() }
    pub(crate) fn path(&self) -> &Path { &self.path }

    fn verify(&self) -> io::Result<()> {
        self.pins.verify().map_err(guard)?;
        if existing(&self.path, &self.extension)? != self.previous {
            return Err(guard("Report destination changed; choose it again".into()));
        }
        self.pins.verify().map_err(guard)
    }
}

pub(crate) fn publish_report(destination: &ReportDestination, bytes: &[u8],
    id: u128, replace_confirmed: bool) -> io::Result<()> {
    stage_and_publish(destination, bytes, id, replace_confirmed, |file| file.write_all(bytes))
}

fn stage_and_publish(
    destination: &ReportDestination,
    bytes: &[u8],
    id: u128,
    replace_confirmed: bool,
    write: impl FnOnce(&mut File) -> io::Result<()>,
) -> io::Result<()> {
    if destination.needs_confirmation() && !replace_confirmed {
        return Err(guard("Report replacement requires explicit consent".into()));
    }
    destination.verify()?;
    let path = destination.path();
    let pins = &destination.pins;
    let staging = path.with_file_name(format!(".pilotodin-report-{id:032x}.tmp"));
    let mut options = OpenOptions::new();
    options.read(true).write(true).create_new(true);
    #[cfg(unix)]
    { use std::os::unix::fs::OpenOptionsExt; options.mode(0o600); }
    #[cfg(windows)]
    { use std::os::windows::fs::OpenOptionsExt; options.share_mode(0x7); }
    let mut file = options.open(&staging)?;
    let initial = boundary::stamp(&file).map_err(guard)?;
    if initial.links != 1 {
        return Err(guard("Report staging identity could not be confirmed".into()));
    }

    let prepared = (|| {
        pins.verify().map_err(guard)?;
        boundary::identity_at(&staging, initial, 1).map_err(guard)?;
        write(&mut file)?;
        file.sync_all()?;
        verify_bytes(&mut file, bytes)?;
        pins.verify().map_err(guard)?;
        boundary::identity_at(&staging, initial, 1).map_err(guard)?;
        destination.verify()
    })();
    drop(file);
    let cleanup = |error: io::Error| {
        match boundary::remove_owned(pins, &staging, initial, 1) {
            Ok(()) => error,
            Err(cleanup_error) => io::Error::new(error.kind(),
                format!("{error}. Could not confirm staged report cleanup: {cleanup_error}")),
        }
    };
    if let Err(error) = prepared { return Err(cleanup(error)); }

    if let Err(error) = destination.verify() { return Err(cleanup(error)); }
    if let Err(error) = boundary::identity_at(&staging, initial, 1).map_err(guard) {
        return Err(cleanup(error));
    }

    let replaced = destination.needs_confirmation();
    // A new destination never overwrites a late collision. An existing,
    // explicitly confirmed, unchanged ordinary report uses same-dir rename.
    let publication = if replaced { fs::rename(&staging, path) }
                      else { fs::hard_link(&staging, path) };
    if let Err(error) = publication { return Err(cleanup(error)); }

    // Never claim success on uncertain identity or bytes, or delete an
    // unconfirmed name. After a successful rename no staging name remains.
    let links = if replaced { 1 } else { 2 };
    pins.verify().map_err(guard)?;
    boundary::identity_at(path, initial, links).map_err(guard)?;
    let mut final_file = boundary::open_named(path).map_err(guard)?;
    if boundary::stamp(&final_file).map_err(guard)?
        != (Stamp { links, ..initial }) {
        return Err(guard("Published report identity could not be confirmed".into()));
    }
    verify_bytes(&mut final_file, bytes)?;
    drop(final_file);
    boundary::identity_at(path, initial, links).map_err(guard)?;
    if !replaced {
        boundary::remove_owned(pins, &staging, initial, 2).map_err(guard)?;
    }
    pins.verify().map_err(guard)?;
    boundary::identity_at(path, initial, 1).map_err(guard)?;
    Ok(())
}

fn verify_bytes(file: &mut File, expected: &[u8]) -> io::Result<()> {
    if file.metadata()?.len() != expected.len() as u64 {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "Saved report size verification failed"));
    }
    file.seek(SeekFrom::Start(0))?;
    let mut buffer = [0; 65_536];
    for expected_chunk in expected.chunks(buffer.len()) {
        let actual_chunk = &mut buffer[..expected_chunk.len()];
        file.read_exact(actual_chunk)?;
        if &*actual_chunk != expected_chunk {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "The saved report failed content verification"));
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering};

    const ORIGINAL: &[u8] = b"%PDF-1.7\noriginal export\n";
    const REPLACEMENT: &[u8] = b"%PDF-1.7\nnew export\n";

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            static NEXT: AtomicUsize = AtomicUsize::new(0);
            let base = std::env::temp_dir();
            #[cfg(not(windows))]
            let base = base.canonicalize().unwrap();
            let root = base.join(format!("pilotodin-report-write-{}-{}",
                std::process::id(), NEXT.fetch_add(1, Ordering::Relaxed)));
            fs::create_dir(&root).unwrap();
            fs::create_dir(root.join("exports")).unwrap();
            fs::create_dir(root.join("exports").join("protected")).unwrap();
            Self(root)
        }
        fn exports(&self) -> PathBuf { self.0.join("exports") }
        fn protected(&self) -> PathBuf { self.exports().join("protected") }
        fn destination(&self) -> PathBuf { self.exports().join("existing.pdf") }
        fn existing_report(&self) -> PathBuf {
            let path = self.destination();
            fs::write(&path, ORIGINAL).unwrap();
            path
        }
        fn admit(&self, path: &Path) -> io::Result<ReportDestination> {
            ReportDestination::admit(path, "pdf", &[self.exports()], &[self.protected()])
        }
        fn assert_single_destination(&self) {
            let entries: Vec<_> = fs::read_dir(self.exports()).unwrap()
                .map(|entry| entry.unwrap().path()).filter(|p| p != &self.protected()).collect();
            assert_eq!(entries, vec![self.destination()]);
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) { let _ = fs::remove_dir_all(&self.0); }
    }

    use crate::desktop_profile::endpoint_identity;
    fn endpoint(path: &Path) -> ((u64,u64), u64, SystemTime, Vec<u8>) {
        let file=File::open(path).unwrap();
        let info=file.metadata().unwrap();
        (endpoint_identity(&file),info.len(),info.modified().unwrap(),fs::read(path).unwrap())
    }

    #[test]
    fn publishes_new_and_explicit_replacement_reports_with_exact_bytes() {
        let fixture = Fixture::new();
        let path = fixture.destination();
        let new = fixture.admit(&path).unwrap();
        assert!(!new.needs_confirmation());
        publish_report(&new, ORIGINAL, 1, false).unwrap();
        drop(new);
        assert_eq!(fs::read(&path).unwrap(), ORIGINAL);
        let mut bytes = REPLACEMENT.to_vec();
        bytes.resize(140_000, 0x81);
        let replace=fixture.admit(&path).unwrap();
        assert!(replace.needs_confirmation());
        publish_report(&replace, &bytes, 2, true).unwrap();
        assert_eq!(fs::read(path).unwrap(), bytes);
        fixture.assert_single_destination();
    }

    #[test]
    fn short_write_error_leaves_the_old_export_intact() {
        let fixture = Fixture::new();
        let path = fixture.existing_report();
        let before=endpoint(&path);
        let destination=fixture.admit(&path).unwrap();
        let failure = stage_and_publish(&destination, REPLACEMENT, 1, true, |file| {
            file.write_all(&REPLACEMENT[..5])?;
            Err(io::Error::new(io::ErrorKind::WriteZero, "injected partial write"))
        });
        assert_eq!(failure.unwrap_err().kind(), io::ErrorKind::WriteZero);
        assert_eq!(endpoint(&path),before);
        fixture.assert_single_destination();
    }

    #[test]
    fn size_and_content_validation_fail_before_replacing_the_destination() {
        let fixture = Fixture::new();
        let path = fixture.existing_report();
        let before=endpoint(&path);
        let destination=fixture.admit(&path).unwrap();
        let mut corrupt = REPLACEMENT.to_vec();
        corrupt[7] ^= 1;
        for (stage, message) in [
            (&REPLACEMENT[..5], "Saved report size verification failed"),
            (corrupt.as_slice(), "The saved report failed content verification"),
        ] {
            let failure = stage_and_publish(&destination, REPLACEMENT, 1, true, |file| file.write_all(stage));
            assert_eq!(failure.unwrap_err().to_string(), message);
            assert_eq!(endpoint(&path),before);
            fixture.assert_single_destination();
        }
    }

    #[test]
    fn directory_destination_is_refused_without_staging() {
        let fixture = Fixture::new();
        let path = fixture.destination();
        fs::create_dir(&path).unwrap();
        let contents = path.join("keep");
        fs::write(&contents, ORIGINAL).unwrap();
        let before=endpoint(&contents);
        assert!(fixture.admit(&path).is_err());
        assert_eq!(endpoint(&contents),before);
        fixture.assert_single_destination();
    }

    #[test]
    fn staging_collision_does_not_change_either_file() {
        let fixture = Fixture::new();
        let path = fixture.existing_report();
        let staging = path.with_file_name(".pilotodin-report-00000000000000000000000000000001.tmp");
        fs::write(&staging, b"existing staging file").unwrap();
        let before=(endpoint(&path),endpoint(&staging));
        let destination=fixture.admit(&path).unwrap();
        let failure = publish_report(&destination, REPLACEMENT, 1, true).unwrap_err();
        assert_eq!(failure.kind(), io::ErrorKind::AlreadyExists);
        assert_eq!((endpoint(&path),endpoint(&staging)),before);
    }

    #[test]
    fn protected_outside_alias_nonreport_and_ambiguous_names_are_refused() {
        let fixture=Fixture::new();
        let source=fixture.protected().join("source.pdf");
        fs::write(&source,ORIGINAL).unwrap();
        let before=endpoint(&source);
        assert!(fixture.admit(&source).is_err());
        assert!(fixture.admit(&fixture.protected().join("new.pdf")).is_err());
        assert!(fixture.admit(&fixture.0.join("outside.pdf")).is_err());
        assert!(fixture.admit(&fixture.exports().join("NUL.pdf")).is_err());
        assert!(fixture.admit(&fixture.exports().join("wrong.csv")).is_err());
        let alias=fixture.exports().join("alias.pdf");
        fs::hard_link(&source,&alias).unwrap();
        assert!(fixture.admit(&alias).is_err());
        assert_eq!(endpoint(&source),before);
        assert_eq!(endpoint(&alias),before);
        let foreign=fixture.exports().join("foreign.pdf");
        fs::write(&foreign,b"ID,Revenue\n1,42\n").unwrap();
        let foreign_before=endpoint(&foreign);
        assert!(fixture.admit(&foreign).is_err());
        assert_eq!(endpoint(&foreign),foreign_before);
        assert!(!fixture.protected().join("new.pdf").exists());
        assert!(!fixture.0.join("outside.pdf").exists());
    }

    #[test]
    fn no_consent_and_changed_target_are_refused_before_publication() {
        let fixture=Fixture::new();
        let path=fixture.existing_report();
        let before=endpoint(&path);
        let destination=fixture.admit(&path).unwrap();
        assert!(publish_report(&destination,REPLACEMENT,1,false).is_err());
        assert_eq!(endpoint(&path),before);
        // Replace the selected name with a different existing report after
        // admission. Even positive consent for the stale identity cannot write.
        let moved=fixture.exports().join("old.pdf");
        fs::rename(&path,&moved).unwrap();
        fs::write(&path,b"%PDF-1.7\nforeign report\n").unwrap();
        let replacement_before=endpoint(&path);
        assert!(publish_report(&destination,REPLACEMENT,2,true).is_err());
        assert_eq!(endpoint(&moved),before);
        assert_eq!(endpoint(&path),replacement_before);
    }

    #[test]
    fn late_collision_during_stage_does_not_clobber() {
        let fixture=Fixture::new();
        let path=fixture.destination();
        let destination=fixture.admit(&path).unwrap();
        let mut foreign=None;
        let result=stage_and_publish(&destination,REPLACEMENT,1,false,|file|{
            file.write_all(REPLACEMENT)?;
            fs::write(&path,ORIGINAL)?;
            foreign=Some(endpoint(&path));
            Ok(())
        });
        assert!(result.is_err());
        assert_eq!(endpoint(&path),foreign.unwrap());
        fixture.assert_single_destination();
    }

    #[cfg(unix)]
    #[test]
    fn redirected_directory_is_refused() {
        let fixture=Fixture::new();
        let source=fixture.protected().join("source.pdf");
        fs::write(&source,ORIGINAL).unwrap();
        let before=endpoint(&source);
        let alias=fixture.exports().join("redirect");
        std::os::unix::fs::symlink(fixture.protected(),&alias).unwrap();
        let refused=fixture.admit(&alias.join("source.pdf")).is_err();
        fs::remove_file(&alias).unwrap();
        assert!(refused);
        assert_eq!(endpoint(&source),before);
    }

    #[cfg(windows)]
    #[test]
    fn redirected_directory_is_refused() {
        let fixture=Fixture::new();
        let source=fixture.protected().join("source.pdf");
        fs::write(&source,ORIGINAL).unwrap();
        let before=endpoint(&source);
        let alias=fixture.exports().join("redirect");
        // Ordinary local NTFS junction in exclusively owned fixture; no
        // system changes or developer-mode/symlink privileges are requested.
        let cmd=std::env::var_os("COMSPEC").expect("Windows command interpreter");
        let result=std::process::Command::new(cmd).args(["/D","/C","mklink","/J"])
            .arg(&alias).arg(fixture.protected()).output().unwrap();
        assert!(result.status.success(),"fixture junction creation failed");
        let refused=fixture.admit(&alias.join("source.pdf")).is_err();
        fs::remove_dir(&alias).unwrap();
        assert!(refused);
        assert_eq!(endpoint(&source),before);
    }
}
