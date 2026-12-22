package VariableAudit;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use List::Util qw(sum);
our @EXPORT_OK=qw(check_variables);
my @decl=qw(local parameter instance static);
my @scopes=qw(local parameter field);
my @miss=qw(unbound ambiguous missing);
my @acc=map {("varAccess_".$_."_read","varAccess_".$_."_write")} @decl;

sub check_variables {
    my ($v,$r,$view)=@_;
    $view//='all';
    my $k=$r->{issue};
    die "view $k" unless $v->{view} eq $view && !$v->{varRepeatedSyntax};
    my %c=map {$_=>$v->{$_}} qw(varSyntax varUnbound_read varUnbound_write),@acc;
    for my $s (@scopes) {
        die "syntax $s $k" unless $v->{"var_".$s."_syntax"}==sum(map {$v->{"var_".$s."_".$_}} @miss,'mapped');
    }
    for my $f (@miss,'mapped') {
        $c{$f eq 'mapped'?'mapped_syntax':$f}=sum(map {$v->{"var_".$_."_".$f}} @scopes);
    }
    die "total $k" unless $c{varSyntax}==sum(@c{qw(mapped_syntax unbound ambiguous missing)});
    die "mapped $k" unless $c{mapped_syntax}==sum(map {$v->{"varMapped_$_"}} @decl,'other');
    for my $t (@decl) {
        die "unmapped $t $k" unless $v->{"varMapped_$t"}+$v->{"varExtra_$t"}==$r->{"decl_$t"};
    }
    die "access $k" unless $r->{boundAccess}==sum(@c{@acc},@$v{qw(varAccess_other_read varAccess_other_write)})
        && $r->{unboundAccess}==$c{varUnbound_read}+$c{varUnbound_write};
    return %c;
}

1;
