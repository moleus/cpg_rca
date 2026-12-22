use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ReportChannels qw(observations);
use ApacheFields qw(digest load_json);
use JSON::PP;

my $w=shift or die 'expected archive path';
my $rules=load_json('whole/constraints42.json');
my $routes=index_by('results/panel-routes.csv',qw(wave issue));
my $latest=index_by('results/twentyfirst-target-reports.csv','issue');
my $before=index_by('results/constraints42.csv',qw(wave issue));
my %groups;
for my $r(rows("results/service-contracts.csv")) {
    $groups{$r->{wave}}{$r->{issue}}=$r;
}
print join(',',qw(wave issue repo logs headers frames rules triggered recentDifficult registered ceiling)),"\n";
for my $v (sort keys %groups) {
    my $set=$groups{$v};
    my $pins=index_by("results/$v-pairs.csv","issue");
    my @pages=sort glob "$w/$v/jira/*/*.json";
    die $v unless @pages;
    my $keep=encode_json({map {$_=>1} keys %$set});
    open my $h,'-|','jq','-c','--argjson','keep',$keep,'.issues[]|select($keep[.key])|[.key,.fields]',@pages or die $!;
    my %data;
    while (<$h>) {
        my ($k,$fields)=@{decode_json($_)};
        my $r=delete $set->{$k};
        my $p=$pins->{$k};
        die "$k inputs" unless $p && $r && digest($fields) eq $p->{fields_sha256} &&
            $p->{repo} eq $r->{repo} && $p->{parent} eq $r->{parent};
        my ($logs,$heads,$frames)=observations($fields->{description});
        my @main=grep {!/^\s*Suppressed:/} @$heads;
        my @size=(scalar @$logs,scalar @main,scalar @$frames);
        die "$k observations" unless $size[0]==$p->{logs};
        my $s=join "\n",@$logs,@main;
        my @active=sort grep {$s=~/$rules->{$_}/ia} keys %$rules;
        my $names=join '+',@active;
        if (my $earlier=delete $before->{"$v/$k"}) {
            die "$k evidence" unless join(',',@size) eq join(',',@$earlier{qw(logs headers frames)})
                && $names eq join('+',sort grep {$earlier->{$_}} keys %$rules);
        }
        my $old=delete $routes->{"$v/$k"};
        my $new=$v eq 'twentyfirst' ? delete $latest->{$k} : undef;
        die "$k missing" if $v eq 'twentyfirst' && !$new;
        my $recent=$old ? $old->{difficult} : $new ? $new->{primary} : 0;
        my $hit=$recent ? ($old ? $old->{base_hit} : $new->{registered}) : '';
        my $limit=$recent ? ($hit || @active ? 1 : 0) : '';
        $data{$k}=join(',',$v,$k,$r->{repo},@size,$names,scalar(@active)?1:0,$recent,$hit,$limit);
    }
    close $h or die $!;
    die $v if keys %$set;
    print "$data{$_}\n" for sort keys %data;
}
die 'missing comparison' if %$routes || %$latest || %$before;
