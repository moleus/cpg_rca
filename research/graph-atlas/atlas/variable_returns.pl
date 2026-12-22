use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $r="whole/results";
my %waves=map {$_=>1} qw(thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth);
my (%ids,%want,%single);
for my $t (rows("results/consistent-targets.csv")) {
    next unless $waves{$t->{wave}};
    my ($k,$i)=@$t{qw(issue id)};
    if ($t->{wave} eq 'sixteenth') {
        die if exists $single{$k};
        $single{$k}=$i;
    }
    $want{$k}{$i}=$t;
}
for my $t (rows("$r/pm-returns/edits.csv")) {
    my ($k,$i)=@$t{qw(issue id)};
    if ($t->{wave} eq 'eighteenth') {
        die if $want{$k}{$i};
        $want{$k}{$i}={%$t,first_mismatch=>$t->{crossed}};
    } else {
        my $a=$want{$k}{$i};
        die "parent $k $i" unless $a && $a->{original}==$t->{original} && $a->{consistent}==$t->{consistent}
          && $a->{first_mismatch}==$t->{crossed};
    }
}
sub remember {
    my ($a,$i)=@_;
    my $k=$a->{issue};
    return unless exists $want{$k};
    die "declaration $k" if exists $ids{$k}{$a->{method}} || !$want{$k}{$i};
    $ids{$k}{$a->{method}}=$i;
}
for my $t (rows("$r/alternatives/top-and-edits.tsv.gz")) {
    remember($t,$t->{id}) if $t->{edit};
}
for my $t (rows("$r/fifteenth-contacts/targets.csv")) {
    remember($t,$t->{declaration}) if $t->{view} eq 'all' && $t->{mode} eq 'receiver';
}
for my $w (qw(seventeenth eighteenth)) {
    remember($_,$_->{id}) for rows("results/$w-edits.csv");
}
for my $t (rows("$r/sixteenth/targets.tsv.gz")) {
    remember($t,$single{$t->{issue}}) if exists $single{$t->{issue}};
}
my @symbols=qw(local parameter instance static store load argument return unresolvedReceiver);
print join(',',qw(wave issue id steps),@symbols,qw(first_mismatch consistent status)),"\n";
for my $w (sort keys %waves) {
    for my $p (rows("$r/$w/variable-census/paths.csv")) {
        my $k=$p->{issue};
        next unless exists $want{$k} && $p->{view} eq 'all' && $p->{mode} eq 'receiver';
        my $i=delete $ids{$k}{$p->{method}} or die "missing $k";
        my $a=delete $want{$k}{$i};
        my ($d,$bad,$v)=@$a{qw(original first_mismatch consistent)};
        die "distance $k $i" unless $w eq $a->{wave} && $p->{matches}==1 && $p->{steps}==($d>24?-1:$d);
        my $code=$p->{steps}<0?'no_short_path':!$bad?'passes':$v<0?'no_alternative':$v>24?'longer':'restored';
        die "flags $k $i" if $bad && $d<=24 && !($p->{argument} && $p->{return})
            || $code eq 'passes' && $v!=$d;
        print join(',',$w,$k,$i,$p->{steps},@$p{@symbols},($p->{steps}<0?'':$bad),$v,$code),"\n";
    }
}
die "extras" if grep {keys %$_} values(%want),values(%ids);
