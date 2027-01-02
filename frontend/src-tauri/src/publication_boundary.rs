//! Shared native export destination and observed file-identity guards.
//! Application-level checks, not hostile-process-proof OS confinement.
use crate::storage_boundary::DirectoryPins;
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
const UNSAFE: &str = "Selected export destination is unavailable or unsafe";

fn same_path(a: &Path, b: &Path) -> bool {
    #[cfg(windows)]
    { a.to_string_lossy().to_lowercase() == b.to_string_lossy().to_lowercase() }
    #[cfg(not(windows))]
    { a == b }
}
fn within(path: &Path, root: &Path) -> bool {
    path.ancestors().any(|part| same_path(part,root))
}
fn redirected(info: &fs::Metadata) -> bool {
    if info.file_type().is_symlink() { return true; }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if info.file_attributes() & 0x400 != 0 { return true; }
    }
    false
}
pub(crate) fn target_absent(path: &Path) -> Result<(), String> {
    match fs::symlink_metadata(path) {
        Err(error) if error.kind()==std::io::ErrorKind::NotFound => Ok(()),
        Ok(_) => Err("Destination exists; choose a new filename. No overwrite is permitted.".into()),
        Err(_) => Err(UNSAFE.into()),
    }
}
pub(crate) fn target_name(path: &Path, extension: &str) -> bool {
    let Some(name) = path.file_name().and_then(|v| v.to_str()) else { return false; };
    if name.is_empty() || name.len() > 240 || name.ends_with(' ') || name.ends_with('.')
        || name.chars().any(|c| c.is_control() || matches!(c,'/'|'\\'|':'|'*'|'?'|'"'|'<'|'>'|'|')) {
        return false;
    }
    let stem = name.split('.').next().unwrap_or("").trim_end_matches(' ').to_ascii_uppercase();
    if stem.is_empty() || matches!(stem.as_str(),"CON"|"PRN"|"AUX"|"NUL"|"CONIN$"|"CONOUT$")
        || ["COM","LPT"].iter().any(|prefix| stem.strip_prefix(*prefix)
            .is_some_and(|suffix| matches!(suffix,"0"|"1"|"2"|"3"|"4"|"5"|"6"|"7"|"8"|"9"|"¹"|"²"|"³"))) {
        return false;
    }
    path.extension().and_then(|v|v.to_str()).is_some_and(|v|v.eq_ignore_ascii_case(extension))
}

/// Only admitted existing user export directories; reject app-owned roots and
/// redirected paths. The caller supplies trusted OS directory roots, not IPC.
pub(crate) struct DestinationPins(Vec<DirectoryPins>);
impl DestinationPins {
    pub(crate) fn verify(&self)->Result<(),String>{
        for pin in &self.0 {pin.verify()?;}
        Ok(())
    }
    fn admit(&mut self,path:&Path)->Result<(),String>{
        let mut pin=DirectoryPins::default();
        pin.admit_existing(path)?;
        self.0.push(pin);
        Ok(())
    }
}
pub(crate) fn admit_destination(path: &Path, extension: &str, allowed: &[PathBuf], protected: &[PathBuf])
    -> Result<DestinationPins, String> {
    if !path.is_absolute() || !target_name(path,extension) || allowed.is_empty() || protected.is_empty() {
        return Err(UNSAFE.into());
    }
    let parent = path.parent().ok_or(UNSAFE)?;
    let mut pins = DestinationPins(Vec::new());
    pins.admit(parent)?;
    let resolved = parent.canonicalize().map_err(|_|UNSAFE)?;
    let mut permitted = false;
    for root in allowed {
        // Refuse redirected/unavailable roots rather than resolving them into
        // a new permission. Exact canonical components avoid granting a
        // differently cased sibling on a case-sensitive Windows directory.
        pins.admit(root)?;
        let root = root.canonicalize().map_err(|_|UNSAFE)?;
        permitted |= resolved.ancestors().any(|part| part == root.as_path());
    }
    if !permitted { return Err(UNSAFE.into()); }
    for root in protected {
        pins.admit(root)?;
        let root = root.canonicalize().map_err(|_|UNSAFE)?;
        if within(&resolved,&root) { return Err(UNSAFE.into()); }
    }
    pins.verify()?;
    Ok(pins)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct Stamp { pub(crate) volume: u64, pub(crate) id: u128, pub(crate) links: u64 }

#[cfg(unix)]
pub(crate) fn stamp(file: &File) -> Result<Stamp,String> {
    use std::os::unix::fs::MetadataExt;
    let m=file.metadata().map_err(|_|UNSAFE)?;
    if !m.is_file() || m.ino()==0 { return Err(UNSAFE.into()); }
    Ok(Stamp { volume:m.dev(),id:m.ino() as u128,links:m.nlink() })
}

#[cfg(windows)]
pub(crate) fn stamp(file: &File) -> Result<Stamp,String> {
    use std::ffi::c_void;
    use std::os::windows::io::AsRawHandle;
    #[repr(C)]
    struct FileId { volume:u64, identifier:[u8;16] }
    #[link(name="kernel32")]
    extern "system" {
        fn GetFileInformationByHandleEx(file:*mut c_void, class:i32,
            buffer:*mut c_void, size:u32)->i32;
    }
    let (attributes,links)=crate::desktop_profile::file_attributes_and_links(file)
        .map_err(|_|UNSAFE)?;
    let mut full=FileId{volume:0,identifier:[0;16]};
    if unsafe {GetFileInformationByHandleEx(file.as_raw_handle(),18,
        (&mut full as *mut FileId).cast(),std::mem::size_of::<FileId>() as u32)}==0 {
        return Err(UNSAFE.into());
    }
    let id=u128::from_le_bytes(full.identifier);
    if id==0 || attributes & (0x10|0x400)!=0 { return Err(UNSAFE.into()); }
    Ok(Stamp{volume:full.volume,id,links:links as u64})
}

pub(crate) fn open_named(path:&Path)->Result<File,String> {
    let m=fs::symlink_metadata(path).map_err(|_|UNSAFE)?;
    if redirected(&m)||!m.is_file(){return Err(UNSAFE.into());}
    let mut options=OpenOptions::new();
    options.read(true);
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        options.share_mode(0x7).custom_flags(0x00200000);
    }
    let file=options.open(path).map_err(|_|UNSAFE)?;
    let after=fs::symlink_metadata(path).map_err(|_|UNSAFE)?;
    if redirected(&after)||!after.is_file(){return Err(UNSAFE.into());}
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let actual=file.metadata().map_err(|_|UNSAFE)?;
        if actual.dev()!=after.dev()||actual.ino()!=after.ino(){return Err(UNSAFE.into());}
    }
    Ok(file)
}
pub(crate) fn identity_at(path:&Path, expected:Stamp, links:u64)->Result<(),String>{
    let actual=stamp(&open_named(path)?)?;
    if actual.volume!=expected.volume||actual.id!=expected.id||actual.links!=links {
        return Err(UNSAFE.into());
    }
    Ok(())
}
pub(crate) fn verify_bytes(file:&mut File, bytes:&[u8])->Result<(),String>{
    if file.metadata().map_err(|_|UNSAFE)?.len()!=bytes.len() as u64 {
        return Err("Dataset byte count differs after writing".into());
    }
    file.seek(SeekFrom::Start(0)).map_err(|_|UNSAFE)?;
    let mut buffer=[0u8;64*1024];
    for expected in bytes.chunks(buffer.len()){
        let actual=&mut buffer[..expected.len()];
        file.read_exact(actual).map_err(|_|UNSAFE)?;
        if &*actual!=expected {return Err("Dataset bytes differ after writing".into());}
    }
    Ok(())
}
pub(crate) fn remove_owned(pins:&DestinationPins,path:&Path,expected:Stamp,links:u64)->Result<(),String>{
    pins.verify()?;
    identity_at(path,expected,links)?;
    fs::remove_file(path).map_err(|_|"Dataset staging cleanup refused; review retained file".into())
}

