use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $f=index_by('results/target-families.csv','issue');
my $expected=index_by('results/consistent-targets.csv',qw(issue id));
my $inventory=index_by('whole/results/pm-transfer/inventory.csv','issue');
my %input=(routes=>'routes',line=>'line-transfer',mass=>'pm-transfer/evaluation',contrast=>'contrast-transfer');
my @families=qw(routes line mass contrast);
my @models=qw(registered initialized);
my (%tables,%by,%arms);
for my $panel (@families) {
    my $path="whole/results/$input{$panel}/edits.csv";
    my $all=index_by($path,qw(issue model id));
    my ($example)=values %$all;
    my %skip=map {$_=>1} qw(wave issue repo model shifts overlap pool id role base);
    $skip{$_}=1 for $panel eq 'line'?qw(loop combined moved_two moved_only shared_union):();
    $skip{half}=1 if $panel eq 'contrast';
    $arms{$panel}=[sort grep {!$skip{$_}} keys %$example];
    for my $h (keys %$all) {
        my $r=$all->{$h};
        if ($r->{wave} eq 'seventeenth' && $panel=~/^(line|routes)$/) {
            delete $all->{$h};
            next;
        }
        die "panel $h" unless $f->{$r->{issue}};
    }
    $tables{$panel}=$all;
}
for my $h (sort keys %$expected) {
    my $x=$expected->{$h};
    next if $x->{overlap} eq 'development';
    my ($q,$id)=@$x{qw(issue id)};
    my $inv=$inventory->{$q};
    die "snapshot $q" unless $inv && $x->{wave} eq $inv->{wave};
    for my $m (@models) {
        my %rank;
        my $agreement;
        for my $p (@families) {
            my $r=delete $tables{$p}{"$q/$m/$id"} or die "missing $h $m $p";
            die "identity $h" unless $r->{repo} eq $x->{repo} && $r->{wave} eq $x->{wave}
                && $r->{overlap}==($x->{overlap} eq 'shared') && $r->{role} eq '';
            $rank{base}//=$r->{base};
            die "base $h" unless $rank{base}==$r->{base} && ($m eq 'initialized' || $x->{rank}==$r->{base});
            $agreement=$r->{agreement} if $p eq 'mass';
            die "half $h" if $p eq 'contrast' && $r->{half}!=$agreement;
            $rank{"$p/$_"}=$r->{$_} for @{$arms{$p}};
        }
        die "coverage $h" if keys(%rank)!=43 || grep {!/^[1-9]\d*$/ || $_>$inv->{pool}} values %rank;
        for my $name (keys %rank) {
            my $v=$by{$q}{$m}{$name}//=$rank{$name};
            $by{$q}{$m}{$name}=$rank{$name} if $rank{$name}<$v;
        }
        $by{$q}{$m}{targets}++;
        $by{$q}{$m}{matched}++ if min(values %rank)<=10;
    }
}
die "extra edits" if grep {keys %$_} values %tables;
print join(',',qw(wave issue repo overlap family gold model base),@families,qw(best matched names)),"\n";
for my $q (sort keys %$f) {
    my $s=$f->{$q};
    for my $m (@models) {
        my $r=delete $by{$q}{$m};
        my $n=delete $r->{targets};
        my $hits=delete $r->{matched};
        die "counts $q" unless $n==$s->{gold} && keys(%$r)==43;
        my $best=min(values %$r);
        my @winners=sort grep {$r->{$_}==$best} keys %$r;
        my @group=map {my $g=$_; min map {$r->{"$g/$_"}} @{$arms{$g}}} @families;
        print join(',',@$s{qw(wave issue repo overlap family gold)},$m,$r->{base},@group,
            $best,$hits//0,join(' ',@winners)),"\n";
    }
    delete $by{$q};
}
die "extra cases" if keys %by;
