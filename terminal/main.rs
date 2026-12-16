// rustc --target wasm32-unknown-unknown --crate-type cdylib -C opt-level=z -C strip=symbols main.rs
// The terminal surface is run by the host: the shell, its folder, and what it shows.
// The module only names it.
#[no_mangle]
pub extern "C" fn input(len: usize) -> *mut u8 {
    vec![0; len].leak().as_mut_ptr()
}

#[no_mangle]
pub unsafe extern "C" fn run(_ptr: *const u8, _len: usize, _surface: u32) -> u64 {
    let result = "Terminal";
    (result.as_ptr() as u64) << 32 | result.len() as u64
}
