use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $out='whole/results';
my $nineteen="$out/nineteenth/evaluation";
my $panel=index_by("results/strict-depth.csv",'issue');
my $fresh=index_by("$nineteen/cases.csv",'issue');
my $ids=index_by("$out/enclosing-ids.csv",qw(issue method));
my $by_id=index_by("$out/enclosing-ids.csv",qw(issue id));
my (%reviewed,%omit,%ranks,%summary);
for my $e (rows("results/enclosing.csv")) {
    my $k=$e->{issue};
    my $name="$e->{path}:$e->{start}-$e->{end} $e->{method}";
    my $m=$ids->{"$k/$name"} or die "missing $k $name";
    die "wave $k" unless $m->{wave} eq $e->{wave};
    $reviewed{$k}++;
    for my $nested (split / /,$e->{nested}) {
        $nested=~s{/}{ };
        die "inner $k $nested" unless exists $ids->{"$k/$e->{path}:$nested"};
    }
    next if $e->{classification} eq 'own';
    die "class" unless $e->{classification} eq 'enclosing_only';
    die "duplicate $k" if $omit{$k}{$m->{id}}++;
}
die "panel" unless keys(%reviewed)==16 && keys(%omit)==8 && keys(%$panel)==228 && keys(%$fresh)==70;
my @models=qw(initialized registered agreement);
for my $e (rows("$out/pm-transfer/evaluation/edits.csv")) {
    my ($k,$id,$m)=@$e{qw(issue id model)};
    die "wave" unless $e->{wave} eq $panel->{$k}{wave};
    die "duplicate" if exists $ranks{$k}{$id}{$m};
    $ranks{$k}{$id}{$m}=$e->{base};
    $ranks{$k}{$id}{agreement}=$e->{agreement} if $m eq 'registered';
}
for my $e (rows("$nineteen/edits.csv")) {
    my ($k,$id)=@$e{qw(issue id)};
    die "duplicate" if exists $ranks{$k}{$id};
    @{$ranks{$k}{$id}}{@models}=@$e{qw(initialized registered mass_agreement)};
}
my $details=@ARGV && shift eq 'details';
print "wave,issue,removed,labels,model,published,direct,hit_lost\n" if $details;
for my $k (sort keys %$panel,keys %$fresh) {
    my $historical=exists $panel->{$k};
    my $c=$historical?$panel->{$k}:$fresh->{$k};
    my $wave=$historical?$c->{wave}:'nineteenth';
    my @g=$historical?('history'):('nineteenth','nineteenth_'.$c->{family});
    push @g,'primary' if !$historical && $c->{family} eq 'separate' && $c->{primary};
    push @g,'difficult' if $historical && $c->{group} ne 'near';
    my @all=sort {$a<=>$b} keys %{$ranks{$k}};
    die "count $k" unless @all==$c->{gold};
    my @direct=grep {!exists $omit{$k}{$_}} @all;
    die "no direct $k" if @all && !@direct;
    for my $id (@all) {
        next unless $reviewed{$k};
        my $f=delete $by_id->{"$k/$id"} or die "identity $k/$id";
        die "pin $k" unless $f->{wave} eq $wave;
    }
    for my $m (@models) {
        my $col=(!$historical && $m eq 'agreement')?'mass_agreement':$m;
        my $before=@all ? min(map {$ranks{$k}{$_}{$m}} @all) : 0;
        my $after=@direct ? min(map {$ranks{$k}{$_}{$m}} @direct) : 0;
        die "published $k/$m" if $before!=$c->{$col} || $after<$before;
        my $hit=$before>0 && $before<=10;
        my $kept=$after>0 && $after<=10;
        if ($details && @direct<@all) {
            print join(',',$wave,$k,join(' ',sort keys %{$omit{$k}}),scalar @all,$m,$before,$after,0+($hit && !$kept)),"\n";
        }
        for my $g (@g) {
            my $r=($summary{$g}{$m}//={});
            $r->{reports}++;
            $r->{labels}+=@all;
            $r->{kept}+=@direct;
            $r->{changed}+=($before!=$after);
            $r->{published}+=$hit;
            $r->{direct}+=$kept;
            $r->{lost}+=($hit && !$kept);
        }
    }
}
die "unused" if keys %$by_id;
exit if $details;
my @fields=qw(reports labels kept changed published direct lost);
print join(',',qw(group model),@fields),"\n";
for my $g (sort keys %summary) {
    print join(',',$g,$_,@{$summary{$g}{$_}}{@fields}),"\n" for @models;
}
