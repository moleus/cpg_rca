use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use PageContract qw(contract);

my $c=contract(shift // die "supply artifact directory");
my %op=(
    0x99=>'ifeq',0x9a=>'ifne',0xa7=>'goto',0xc6=>'ifnull',0xb2=>'getstatic',
    0xb4=>'getfield',0xb5=>'putfield',0xb6=>'invokevirtual',0xb7=>'invokespecial',
    0xb8=>'invokestatic',0xb9=>'invokeinterface',0xbb=>'new',0xb0=>'areturn',0xbf=>'athrow',
);
print "stage,method,code_sha256,pc,operation,operand\n";
for my $m(qw(helper from bridge capture decode window)) {
    my $f=$c->{$m};
    my @row=($m,@$f{qw(method digest)});
    for my $pc(sort {$a<=>$b} keys %{$f->{at}}) {
        my ($code,$value)=@{$f->{at}{$pc}};
        next unless $op{$code};
        print join(',',@row,$pc,$op{$code},$value),"\n";
    }
    for my $t(@{$f->{catch}}) {
        print join(',',@row,$t->[2],'catch',"$t->[3] [$t->[0] $t->[1])"),"\n";
    }
}
