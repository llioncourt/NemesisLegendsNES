# An openMSX code breakpoint links the ROM table lookup, allocator and selected slot.
set ::wf [open [file join $::env(WAVE_OUT) trace.tsv] w]
fconfigure $::wf -buffering line
puts $::wf "event\tframe\tstage\tscroll\tserial\ttable\tcursor\ttype\tx\ty\tcaller\tix\tparam\tbank"
set ::wn 0
set ::wreq {}
set ::tab 0
set ::idx 0
set ::wfno 0
proc wave_tick {} {incr ::wfno;after frame wave_tick}
after frame wave_tick
proc wlog {kind args} {
 set d [expr {[peek $::wscroll]+256*[peek [expr {$::wscroll+1}]]}]
 puts $::wf [join [list $kind $::wfno [peek $::wstage] $d {*}$args [peek 0xf0f1]] "\t"]
}
proc wrequest {} {
 incr ::wn
 set sp [reg SP];set ret [expr {[peek $sp]+256*[peek [expr {($sp+1)&65535}]]}]
 set ::wreq [list $::wn $::tab $::idx [reg A] [reg D] [reg E] $ret 0 [reg C]]
 wlog request {*}$::wreq
}
proc waccept {} {
 if {[llength $::wreq]!=9} {return}
 set ix [reg IX]
 if {[peek $ix]!=[lindex $::wreq 3] || $ix<$::wfirst || $ix>=$::wlast} {return}
 wlog birth {*}[lreplace $::wreq 7 7 $ix]
 set ::wreq {}
}
proc wtable {} {set ::tab [reg HL];set ::idx [reg A]}
if {$::env(WAVE_GAME) eq "salamander"} {
 set ::wstage 0xe301;set ::wscroll 0xe302
 set ::wfirst 0xe700;set ::wlast 0xea00
 set ent 0x65bd;set accept 0x66ba
 debug breakpoint create -address 0x7139 -condition {[peek 0x7139]==0xf5 && [peek 0xf0f2]==14} -command wtable
} elseif {$::env(WAVE_GAME) eq "nemesis3"} {
 set ::wstage 0xe361;set ::wscroll 0xe363
 set ::wfirst 0xe800;set ::wlast 0xeb00
 set ent 0x765b;set accept 0x7744
 debug breakpoint create -address 0x6dcd -condition {[peek 0xf0f1]==1 && [peek 0xf0f2]==6} -command wtable
} else {
 set ::wstage 0xe201;set ::wscroll 0xe203
 set ::wfirst 0xe600;set ::wlast 0xe940
 set ent 0x4d1e;set accept 0x4de2
}
set cond {[peek $::wstage]==$::env(WAVE_STAGE) && ($::env(WAVE_GAME) eq "gradius2" || [peek 0xf0f1]==1)}
debug breakpoint create -address $ent -condition $cond -command wrequest
debug breakpoint create -address $accept -condition $cond -command waccept
